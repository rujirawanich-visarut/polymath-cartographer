"""Independent expectations for recorded adjacency, not real-world conformance."""
import copy
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import runpy
from contextlib import redirect_stdout, redirect_stderr
import subprocess
import sys
import unittest
import zipfile

from test_copilot_portability import scratch, RELEASE, SKILL, ARCHIVE


def graph():
    return {'schema_version': '1.0.0', 'nodes': [{'id': n} for n in 'ABC'], 'edges': [
        {'id': 'ab', 'source': 'A', 'target': 'B', 'kind': 'sequence'},
        {'id': 'bc', 'source': 'B', 'target': 'C', 'kind': 'sequence'}]}


def trace():
    return {'schema_version': '1.0.0', 'observation_window': {
        'start': '2026-10-01T00:00:00Z', 'end': '2026-10-24T00:00:00Z'},
        'scope': 'Synthetic workflow v1, sampled cases only',
        'coverage': {'status': 'unknown', 'limitations': ['Logging completeness unknown']},
        'source_ref': 'synthetic-fixture', 'model_ref': 'synthetic-model-v1',
        'mapping': {'รับ': 'A', 'ตรวจ': 'B', 'ส่ง': 'C'}, 'events': [
            {'event_id': 'a', 'case_id': 'one', 'activity': 'รับ', 'order': 0},
            {'event_id': 'b', 'case_id': 'one', 'activity': 'ตรวจ', 'order': 1},
            {'event_id': 'c', 'case_id': 'one', 'activity': 'ส่ง', 'order': 2}]}


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('trace_under_test', SKILL / 'scripts/compare_trace.py')
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def test_complete_chain_counts(self):
        result = self.mod.compare(graph(), trace())
        self.assertEqual(result['visits'], {'A': 1, 'B': 1, 'C': 1})
        self.assertEqual([(x['edge_id'], x['count']) for x in result['sequence_edges']], [('ab', 1), ('bc', 1)])
        self.assertEqual(result['discrepancy_candidates'], [])
        self.assertEqual(result['coverage']['status'], 'unknown')
        self.assertEqual(result['counts'], {'events': 3, 'cases': 1, 'recorded_adjacent_pairs': 2})

    def test_missing_middle_is_scoped_candidate(self):
        data = trace(); data['events'].pop(1)
        result = self.mod.compare(graph(), data)
        self.assertEqual(result['visits']['B'], 0)
        self.assertEqual(result['discrepancy_candidates'], [{'source': 'A', 'target': 'C', 'count': 1}])
        self.assertEqual([x['seen_in_supplied_traces'] for x in result['sequence_edges']], [False, False])
        self.assertIn('not proof', ' '.join(result['limitations']))

    def test_interleaving_does_not_create_cross_case_edges(self):
        data = trace()
        data['events'] = [
            {'event_id': 'b', 'case_id': 'y', 'activity': 'ส่ง', 'order': 9},
            {'event_id': 'a', 'case_id': 'x', 'activity': 'รับ', 'order': 0}]
        result = self.mod.compare(graph(), data)
        self.assertEqual(result['counts']['cases'], 2)
        self.assertEqual(result['adjacent_pairs'], [])

    def test_explicit_order_beats_file_order_and_timestamp(self):
        data = trace(); data['events'].reverse()
        for event in data['events']: event['timestamp'] = '2026-10-02T00:00:00Z'
        self.assertEqual(self.mod.compare(graph(), data)['adjacent_pairs'], [
            {'source': 'A', 'target': 'B', 'count': 1}, {'source': 'B', 'target': 'C', 'count': 1}])

    def test_loops_aliases_parallel_model_edges(self):
        data = trace(); data['mapping']['受'] = 'A'
        data['events'] = [dict(event_id=str(i), case_id='x', activity=a, order=i)
                          for i, a in enumerate(['受', 'ตรวจ', 'รับ', 'ตรวจ', 'ส่ง'])]
        model = graph(); model['edges'].append(dict(id='ab2', source='A', target='B', kind='sequence'))
        result = self.mod.compare(model, data)
        self.assertEqual(result['visits'], {'A': 2, 'B': 2, 'C': 1})
        self.assertEqual([x['count'] for x in result['sequence_edges']], [2, 1, 2])
        self.assertEqual(result['discrepancy_candidates'], [{'source': 'B', 'target': 'A', 'count': 1}])

    def test_non_sequence_edges_do_not_authorize_comparison(self):
        for kind in ['causal', 'dependency', 'information_flow', 'unspecified']:
            model = graph()
            for edge in model['edges']: edge['kind'] = kind
            result = self.mod.compare(model, trace())
            self.assertFalse(result['comparison_available'])
            self.assertEqual(result['status'], 'not_assessable')
            self.assertEqual(result['discrepancy_candidates'], [])
            self.assertEqual(result['sequence_edges'], [])

    def test_other_edge_kind_does_not_hide_sequence_discrepancy(self):
        model, data = graph(), trace()
        model['edges'].append(dict(id='ac', source='A', target='C', kind='dependency'))
        data['events'].pop(1)
        self.assertEqual(self.mod.compare(model, data)['discrepancy_candidates'], [
            {'source': 'A', 'target': 'C', 'count': 1}])

    def test_all_short_traces_against_independent_pair_count_oracle(self):
        # 121 sequences: independent slice/count expectations, not helper calls.
        labels = {'A': 'รับ', 'B': 'ตรวจ', 'C': 'ส่ง'}
        for length in range(5):
            for sequence in itertools.product('ABC', repeat=length):
                data = trace()
                data['events'] = [dict(event_id=str(i), case_id='x', activity=labels[node], order=i)
                                  for i, node in enumerate(sequence)]
                result = self.mod.compare(graph(), data)
                expected = {}
                for index in range(max(0, length - 1)):
                    pair = sequence[index:index + 2]
                    expected[pair] = expected.get(pair, 0) + 1
                actual = {(x['source'], x['target']): x['count'] for x in result['adjacent_pairs']}
                self.assertEqual(actual, expected, sequence)
                self.assertEqual(result['visits'], {n: sequence.count(n) for n in 'ABC'})

    def test_empty_traces_not_assessable(self):
        data = trace(); data['events'] = []
        result = self.mod.compare(graph(), data)
        self.assertFalse(result['comparison_available'])
        self.assertEqual(result['status'], 'not_assessable')

    def test_input_not_mutated(self):
        model, data = graph(), trace(); before = copy.deepcopy((model, data))
        self.mod.compare(model, data)
        self.assertEqual((model, data), before)

    def test_reject_invalid_typed_inputs_and_mapping(self):
        variants = []
        for key, value in [('schema_version', '2'), ('extra', True), ('events', {}), ('mapping', []),
                           ('scope', ''), ('coverage', {'status': 'complete', 'limitations': []}),
                           ('observation_window', {'start': '2026-10-24', 'end': '2026-10-01'})]:
            d = trace(); d[key] = value; variants.append(d)
        for key, value in [('order', True), ('order', -1), ('order', 1.5), ('order', 2**54),
                           ('activity', 'unknown'), ('event_id', ''), ('case_id', []),
                           ('timestamp', 'not-time'), ('timestamp', '2030-01-01T00:00:00Z'), ('extra', 1)]:
            d = trace(); d['events'][0][key] = value; variants.append(d)
        d = trace(); d['events'][1]['order'] = 0; variants.append(d)
        d = trace(); d['events'][1]['event_id'] = 'a'; variants.append(d)
        d = trace(); d['mapping']['รับ'] = 'missing'; variants.append(d)
        d = trace(); d['coverage']['extra'] = 1; variants.append(d)
        for data in variants:
            with self.subTest(data=data), self.assertRaises(ValueError): self.mod.compare(graph(), data)

    def test_limits_and_maximum_valid_trace(self):
        data = trace()
        data['events'] = [dict(event_id=str(i), case_id='x', activity='รับ', order=i) for i in range(10000)]
        result = self.mod.compare(graph(), data)
        self.assertEqual(result['counts']['recorded_adjacent_pairs'], 9999)
        data['events'].append(dict(event_id='last', case_id='x', activity='รับ', order=10000))
        with self.assertRaises(ValueError): self.mod.compare(graph(), data)
        data = trace(); data['events'] = [dict(event_id=str(i), case_id=str(i), activity='รับ', order=0) for i in range(1001)]
        with self.assertRaises(ValueError): self.mod.compare(graph(), data)

    def invoke(self, directory, text=None, csv_text=None, env=None, extracted=None):
        model = directory / 'graph.json'; model.write_text(json.dumps(graph()), encoding='utf-8')
        data = directory / 'trace.json'; data.write_text(text or json.dumps(trace()), encoding='utf-8')
        command = [sys.executable, '-B', str(extracted or SKILL / 'scripts/compare_trace.py'), str(model), str(data)]
        if csv_text is not None:
            csv_file = directory / 'ข้อมูล.csv'; csv_file.write_text(csv_text, encoding='utf-8')
            command += ['--csv', str(csv_file)]
        return subprocess.run(command, cwd=directory, capture_output=True, encoding='ascii', env=env, timeout=20)

    def test_cli_ascii_unicode_and_inert_labels(self):
        with scratch() as directory:
            data = trace(); label = '=cmd("do not execute 🌸")'
            data['mapping'][label] = 'A'; data['events'][0]['activity'] = label
            result = self.invoke(directory, json.dumps(data), env=dict(os.environ, PYTHONIOENCODING='ascii'))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['mapping'][label], 'A')

    def test_cli_rejects_json_duplicates_nonfinite_and_size_without_stdout(self):
        for text in ['{"schema_version":"1.0.0","schema_version":"1.0.0"}', '{"x":NaN}',
                     '{"x":1e999}', '[', ' ' * (5 * 1024 * 1024 + 1)]:
            with scratch() as directory:
                result = self.invoke(directory, text)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertEqual(json.loads(result.stderr)['status'], 'invalid_or_unsupported_input')

    def test_csv_bom_quoted_fields_and_explicit_columns(self):
        data = trace(); del data['events']
        data['csv'] = {'columns': {'event_id': 'id', 'case_id': 'case', 'activity': 'act', 'order': 'seq'}}
        data['mapping'] = {'รับ,งาน': 'A', 'ตรวจ': 'B', 'ส่ง': 'C'}
        with scratch() as directory:
            result = self.invoke(directory, json.dumps(data), '\ufeffid,case,act,seq\na,x,"รับ,งาน",0\nb,x,ตรวจ,1\nc,x,ส่ง,2\n')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['visits'], {'A': 1, 'B': 1, 'C': 1})

    def test_csv_rejects_ambiguous_columns_rows_orders_and_dual_events(self):
        data = trace(); del data['events']
        data['csv'] = {'columns': {'event_id': 'id', 'case_id': 'case', 'activity': 'act', 'order': 'seq'}}
        rows = ['id,id,act,seq\na,x,รับ,0\n', 'id,case,act\na,x,รับ\n',
                'id,case,act,seq\na,x,รับ\n', 'id,case,act,seq\na,x,รับ,0,extra\n',
                'id,case,act,seq\na,x,รับ,0.5\n', 'id,case,act,seq\na,x,รับ,1e2\n',
                'id,case,act,seq\na,x,"รับ,0\n']
        for csv_text in rows:
            with scratch() as directory:
                result = self.invoke(directory, json.dumps(data), csv_text)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, '')
        data['events'] = []
        with scratch() as directory:
            self.assertEqual(self.invoke(directory, json.dumps(data), 'id,case,act,seq\n').returncode, 2)

    def test_runpy_without_shell_from_unrelated_cwd(self):
        with scratch() as directory:
            model = directory / 'g.json'; model.write_text(json.dumps(graph()), encoding='utf-8')
            data = directory / 't.json'; data.write_text(json.dumps(trace()), encoding='utf-8')
            old = sys.argv[:]; out, err = io.StringIO(), io.StringIO()
            try:
                sys.argv = [str(SKILL / 'scripts/compare_trace.py'), str(model), str(data)]
                with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as exited:
                    runpy.run_path(str(SKILL / 'scripts/compare_trace.py'), run_name='__main__')
            finally: sys.argv = old
            self.assertEqual(exited.exception.code, 0)
            self.assertEqual(json.loads(out.getvalue())['counts']['events'], 3)
            self.assertEqual(err.getvalue(), '')

    def test_extracted_zip_trace_cli(self):
        with scratch() as directory:
            with zipfile.ZipFile(ARCHIVE) as archive:
                for entry in archive.infolist():
                    target = directory / entry.filename
                    self.assertTrue(target.resolve().is_relative_to(directory.resolve()))
                    target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(archive.read(entry))
            result = self.invoke(directory, extracted=directory / 'scripts/compare_trace.py')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['counts']['recorded_adjacent_pairs'], 2)


if __name__ == '__main__': unittest.main()
