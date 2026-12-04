"""Discriminating checks for the 2.0.1 repairs; no model/tenant claims."""
import contextlib
import copy
from fractions import Fraction
import importlib.util
import io
import itertools
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
import unittest

from test_copilot_portability import SKILL, scratch


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cart = load('patch_cartographer', SKILL / 'scripts/analyze_graph.py')


def flow(capacity, threshold=None):
    g = {'schema_version': '2.0.0', 'nodes': [{'id': 'S'}, {'id': 'T'}],
         'edges': [{'id': 'e', 'source': 'S', 'target': 'T', 'capacity': capacity}],
         'entry_nodes': ['S'], 'target_nodes': ['T']}
    if threshold is not None:
        g['flow_threshold'] = threshold
    return cart.analyze(g)['structural_observations']['weighted_flow_analysis']['pairs'][0]


class NumericRepairs(unittest.TestCase):
    def test_threshold_uses_unrounded_flow(self):
        result = flow(0.6000004, 0.6000002)
        self.assertEqual(result['max_flow'], 0.6000004)
        self.assertFalse(result['below_threshold'])

    def test_small_and_subnormal_positive_capacities_survive(self):
        for value in (1e-7, 1e-10, 1e-300, 5e-324):
            with self.subTest(value=value):
                result = flow(value, value)
                self.assertEqual(result['max_flow'], value)
                self.assertFalse(result['below_threshold'])
                self.assertEqual(result['status'], 'computed')

    def test_threshold_below_equal_and_above(self):
        for threshold, expected in [(0.2999999, False), (0.3, False), (0.3000001, True)]:
            self.assertEqual(flow(0.3, threshold)['below_threshold'], expected)

    def test_decimal_parallel_sum_compares_before_float_export(self):
        g = {'schema_version': '2.0.0', 'nodes': [{'id': 'S'}, {'id': 'T'}],
             'edges': [{'id': 'a', 'source': 'S', 'target': 'T', 'capacity': 0.1},
                       {'id': 'b', 'source': 'S', 'target': 'T', 'capacity': 0.2}],
             'entry_nodes': ['S'], 'target_nodes': ['T'], 'flow_threshold': 0.3}
        r = cart.analyze(g)['structural_observations']['weighted_flow_analysis']['pairs'][0]
        self.assertEqual(r['max_flow'], 0.3)
        self.assertFalse(r['below_threshold'])

    def test_large_capacity_has_no_infinite_sentinel_overflow(self):
        self.assertEqual(flow(1e308)['max_flow'], 1e308)

    def test_oversize_integer_rejects_cleanly(self):
        with self.assertRaises(cart.InputError):
            flow(10 ** 400)

    def test_output_overflow_rejects_without_partial_stdout(self):
        g = {'schema_version': '2.0.0', 'nodes': [{'id': 'S'}, {'id': 'T'}],
             'edges': [{'id': f'e{i}', 'source': 'S', 'target': 'T', 'capacity': 1e308}
                       for i in range(2)], 'entry_nodes': ['S'], 'target_nodes': ['T']}
        with scratch() as directory:
            f = directory / 'overflow.json'
            f.write_text(json.dumps(g), encoding='utf-8')
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = cart.main([str(f)])
            self.assertEqual(status, 2)
            self.assertEqual(out.getvalue(), '')
            self.assertIn('output range', json.loads(err.getvalue())['error'])

    def test_weighted_three_node_graphs_against_cut_enumeration(self):
        # Independent minimum-cut oracle, including node capacities and cycles.
        possible = list(itertools.permutations('SBT', 2))
        for mask in range(1 << len(possible)):
            nodes = [{'id': 'S', 'capacity': 0.7}, {'id': 'B', 'capacity': 0.2},
                     {'id': 'T', 'capacity': 0.6}]
            edges = [{'id': f'e{i}', 'source': u, 'target': v, 'capacity': 0.3}
                     for i, (u, v) in enumerate(possible) if mask & (1 << i)]
            g = {'schema_version': '2.0.0', 'nodes': nodes, 'edges': edges,
                 'entry_nodes': ['S'], 'target_nodes': ['T']}
            split = [(n['id'] + 'i', n['id'] + 'o', Fraction(str(n['capacity']))) for n in nodes]
            split += [(e['source'] + 'o', e['target'] + 'i', Fraction(str(e['capacity']))) for e in edges]
            middle = ['So', 'Bi', 'Bo', 'Ti']
            cut_values = []
            for bits in range(16):
                left = {'Si'} | {n for i, n in enumerate(middle) if bits & (1 << i)}
                cut_values.append(sum((c for u, v, c in split if u in left and v not in left), Fraction(0)))
            r = cart.analyze(g)['structural_observations']['weighted_flow_analysis']['pairs'][0]
            self.assertEqual(r['max_flow'], float(min(cut_values)), mask)


class MermaidRepairs(unittest.TestCase):
    def test_legacy_square_labels_allow_parentheses_and_braces(self):
        g = cart.parse_mermaid('flowchart LR\nA[Review (Finance) {draft}] --> B[Ready]')
        self.assertEqual(g['nodes'][0]['label'], 'Review (Finance) {draft}')

    def test_cross_group_bare_reference_preserves_membership(self):
        g = cart.parse_mermaid('flowchart LR\nsubgraph A[Team A]\nX[Review]\nend\n'
                               'subgraph B[Team B]\nY[Submit] --> X\nend')
        self.assertEqual({n['id']: n['cluster'] for n in g['nodes']}, {'X': 'Team A', 'Y': 'Team B'})

    def test_existing_ungrouped_reference_is_not_adopted(self):
        g = cart.parse_mermaid('flowchart LR\nX[External]\nsubgraph B\nY --> X\nend')
        by_id = {n['id']: n for n in g['nodes']}
        self.assertNotIn('cluster', by_id['X'])
        self.assertEqual(by_id['Y']['cluster'], 'B')

    def test_duplicate_labels_ids_and_conflicting_membership_reject(self):
        for source in [
            'subgraph A[Same]\nX\nend\nsubgraph B[Same]\nY\nend',
            'subgraph A\nX\nend\nsubgraph A\nY\nend',
            'subgraph A\nX[First]\nend\nsubgraph B\nX[First]\nend',
        ]:
            with self.subTest(source=source), self.assertRaises(cart.InputError):
                cart.parse_mermaid('flowchart LR\n' + source)


class LoaderRepairs(unittest.TestCase):
    def test_two_relocated_helpers_and_legacy_cache_are_isolated(self):
        with scratch() as directory:
            before = set(sys.modules)
            legacy_name = 'cartographer_graph_helper'
            original = sys.modules.get(legacy_name)
            sys.modules[legacy_name] = SimpleNamespace(legacy=True)
            try:
                helpers = []
                for tag in ('a', 'b'):
                    dest = directory / tag
                    dest.mkdir()
                    shutil.copyfile(SKILL / 'scripts/compare_trace.py', dest / 'compare_trace.py')
                    (dest / 'analyze_graph.py').write_text(f"identity = '{tag}'\n", encoding='utf-8')
                    trace = load('relocated_trace_' + tag, dest / 'compare_trace.py')
                    helper = trace.graph_module()
                    self.assertEqual(helper.identity, tag)
                    self.assertIs(trace.graph_module(), helper)
                    helpers.append(helper)
                self.assertIsNot(helpers[0], helpers[1])
            finally:
                for name in set(sys.modules) - before:
                    if name.startswith('cartographer_graph_helper_'):
                        sys.modules.pop(name, None)
                if original is None:
                    sys.modules.pop(legacy_name, None)
                else:
                    sys.modules[legacy_name] = original

    def test_failed_import_is_not_cached(self):
        with scratch() as directory:
            shutil.copyfile(SKILL / 'scripts/compare_trace.py', directory / 'compare_trace.py')
            helper_path = directory / 'analyze_graph.py'
            helper_path.write_text("raise RuntimeError('synthetic load failure')\n", encoding='utf-8')
            trace = load('failed_helper_trace', directory / 'compare_trace.py')
            before = set(sys.modules)
            with self.assertRaises(RuntimeError):
                trace.graph_module()
            self.assertEqual(set(sys.modules), before)
            helper_path.write_text('identity = 42\n', encoding='utf-8')
            try:
                self.assertEqual(trace.graph_module().identity, 42)
            finally:
                for name in set(sys.modules) - before:
                    sys.modules.pop(name, None)


class OmissionChecks(unittest.TestCase):
    def test_v2_without_annotations_does_not_invent_scores_or_capacities(self):
        g = {'schema_version': '2.0.0', 'nodes': [{'id': 'S'}, {'id': 'T'}],
             'edges': [{'id': 'e', 'source': 'S', 'target': 'T'}]}
        before = copy.deepcopy(g)
        r = cart.analyze(g)['structural_observations']
        self.assertFalse(r['weighted_flow_analysis']['available'])
        self.assertFalse(r['min_form_chain_analysis']['available'])
        self.assertEqual(g, before)

    def test_disconnected_scored_node_is_included_only_in_rating_summary(self):
        g = {'schema_version': '2.0.0', 'nodes': [{'id': 'S', 'step_score': 0.9},
             {'id': 'T'}, {'id': 'Unused', 'step_score': 0.1}],
             'edges': [{'id': 'e', 'source': 'S', 'target': 'T'}]}
        r = cart.analyze(g)['structural_observations']
        self.assertEqual(r['min_form_chain_analysis']['weakest_nodes'], ['Unused'])
        self.assertFalse(r['weighted_flow_analysis']['available'])


if __name__ == '__main__':
    unittest.main()
