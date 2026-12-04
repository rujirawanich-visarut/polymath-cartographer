"""Behavioral tests and exhaustive small-graph oracle checks (v2.0.0 backward-compatible with 1.0.0)."""
import contextlib
import copy
import importlib.util
import io
import itertools
import json
from pathlib import Path
import shutil
import unittest
import uuid

MODULE = Path(__file__).resolve().parents[2] / "skill" / "polymath-cartographer" / "scripts" / "analyze_graph.py"
spec = importlib.util.spec_from_file_location("cartographer", MODULE)
cart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cart)


def graph(nodes="ABC", pairs=(("A", "B"), ("B", "C"))):
    return {"schema_version": "1.0.0", "nodes": [{"id": n} for n in nodes],
            "edges": [{"id": f"e{i}", "source": a, "target": b} for i, (a, b) in enumerate(pairs)]}


def observations(value):
    return cart.analyze(value)["structural_observations"]


@contextlib.contextmanager
def temporary_files():
    parent = Path(__file__).resolve().parent
    directory = parent / (".test-" + uuid.uuid4().hex)
    directory.mkdir(mode=0o777)
    try:
        yield directory
    finally:
        if directory.resolve().parent != parent or directory.is_symlink():
            raise RuntimeError("test cleanup path escaped test workspace")
        shutil.rmtree(directory)


class StructureTests(unittest.TestCase):
    def test_chain_cut_and_layers(self):
        g = graph()
        g.update(entry_nodes=["A"], target_nodes=["C"])
        result = observations(g)
        self.assertEqual([x["node"] for x in result["intermediate_node_cuts"]], ["B"])
        self.assertEqual(result["dependency_layers"], [[["A"]], [["B"]], [["C"]]])
        self.assertEqual(result["sinks"], ["C"])

    def test_redundant_paths_have_no_intermediate_cut(self):
        g = graph("ABCD", (("A", "B"), ("B", "D"), ("A", "C"), ("C", "D")))
        g.update(entry_nodes=["A"], target_nodes=["D"])
        self.assertEqual(observations(g)["intermediate_node_cuts"], [])

    def test_unreachable_is_not_new_failure(self):
        g = graph("ABC", (("A", "B"),))
        g.update(entry_nodes=["A"], target_nodes=["C"])
        result = observations(g)
        self.assertEqual(result["intermediate_node_cuts"], [])
        self.assertEqual(result["unreachable_declared_pairs"], [{"entry": "A", "target": "C"}])
        self.assertEqual(result["orphans"], ["C"])

    def test_no_endpoints_no_claimed_cut_analysis(self):
        self.assertFalse(observations(graph())["cut_analysis_available"])

    def test_unsigned_cycle_not_causal(self):
        result = observations(graph("AB", (("A", "B"), ("B", "A"))))
        self.assertEqual(result["cyclic_components"][0]["classification"], "unclassified")

    def test_causal_parity(self):
        for signs, expected in [(('+', '+'), 'reinforcing_candidate'), (('+', '-'), 'balancing_candidate'), (('-', '-'), 'reinforcing_candidate')]:
            with self.subTest(signs=signs):
                g = graph("AB", (("A", "B"), ("B", "A")))
                for edge, sign in zip(g["edges"], signs):
                    edge.update(kind="causal", sign=sign)
                self.assertEqual(observations(g)["cyclic_components"][0]["classification"], expected)

    def test_branched_causal_component_unclassified(self):
        g = graph("ABC", (("A", "B"), ("B", "A"), ("A", "C"), ("C", "A")))
        for edge in g["edges"]:
            edge.update(kind="causal", sign="+")
        self.assertEqual(observations(g)["cyclic_components"][0]["classification"], "unclassified")

    def test_parallel_edges_preserved_not_double_centrality(self):
        g = graph("AB", (("A", "B"), ("A", "B")))
        result = cart.analyze(g)
        self.assertEqual(len(result["graph"]["edges"]), 2)
        self.assertEqual(result["structural_observations"]["degree_centrality"]["A"]["out"], 1)

    def test_self_loop_is_cycle_not_orphan_or_degree(self):
        result = observations(graph("A", (("A", "A"),)))
        self.assertEqual(result["cyclic_components"][0]["nodes"], ["A"])
        self.assertEqual(result["orphans"], [])
        self.assertEqual(result["degree_centrality"]["A"], {"in": 0, "out": 0})

    def test_hierarchy_clusters_and_immutability(self):
        g = graph()
        g["nodes"][1].update(parent="A", cluster="team")
        before = copy.deepcopy(g)
        result = observations(g)
        self.assertEqual(g, before)
        self.assertEqual(result["hierarchy"], [{"child": "B", "parent": "A"}])
        self.assertEqual(result["clusters"], {"team": ["B"]})

    def test_exhaustive_three_node_graphs_against_independent_oracle(self):
        ids = "ABC"
        possible = list(itertools.product(ids, repeat=2))
        for mask in range(1 << len(possible)):
            pairs = [p for i, p in enumerate(possible) if mask & (1 << i)]
            g = graph(ids, pairs)
            g.update(entry_nodes=list(ids), target_nodes=list(ids))
            result = observations(g)

            def closure(removed=None):
                active = [n for n in ids if n != removed]
                reach = {(a, b): a == b or (a, b) in pairs for a in active for b in active}
                for mid in active:
                    for a in active:
                        for b in active:
                            reach[a, b] |= reach[a, mid] and reach[mid, b]
                return reach

            base = closure()
            expected_groups = {tuple(b for b in ids if base[a, b] and base[b, a]) for a in ids}
            self.assertEqual({tuple(c) for c in result["strongly_connected_components"]}, expected_groups, mask)
            expected_cuts = set()
            for removed in ids:
                after = closure(removed)
                for a, b in itertools.permutations([n for n in ids if n != removed], 2):
                    if base[a, b] and not after[a, b]:
                        expected_cuts.add((removed, a, b))
            actual_cuts = {(c["node"], c["entry"], t) for c in result["intermediate_node_cuts"] for t in c["disconnected_targets"]}
            self.assertEqual(actual_cuts, expected_cuts, mask)

    def test_maximum_chain(self):
        ids = [f"n{i}" for i in range(200)]
        g = graph(ids, list(zip(ids, ids[1:])))
        self.assertEqual(len(observations(g)["dependency_layers"]), 200)


class ValidationTests(unittest.TestCase):
    def test_reject_invalid_graph_variants(self):
        cases = []
        g = graph(); g["nodes"].append({"id": "A"}); cases.append(g)
        g = graph(); g["edges"][0]["target"] = "Missing"; cases.append(g)
        g = graph(); g["edges"][0]["sign"] = "+"; cases.append(g)
        g = graph(); g["edges"][0]["kind"] = []; cases.append(g)
        g = graph(); g["nodes"][0]["parent"] = "B"; g["nodes"][1]["parent"] = "A"; cases.append(g)
        g = graph(); g["nodes"][0]["parent"] = "Z"; cases.append(g)
        g = graph(); g["edges"][1]["id"] = "e0"; cases.append(g)
        g = graph(); g["entry_nodes"] = ["A", "A"]; cases.append(g)
        g = graph(); g["target_nodes"] = [False]; cases.append(g)
        g = graph(); g["approved"] = True; cases.append(g)
        g = graph(); g["nodes"][0]["label"] = ""; cases.append(g)
        # v2-only fields must still reject on schema 1.0.0
        g = graph(); g["nodes"][0]["capacity"] = 1.0; cases.append(g)
        cases.extend([None, [], {"schema_version": "1.0.0", "nodes": [], "edges": []}, graph([f"n{i}" for i in range(201)], ())])
        for index, value in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(cart.InputError):
                cart.analyze(value)

    def test_mermaid_inline_and_line_refs(self):
        g = cart.parse_mermaid("flowchart LR\n%% comment\nA[เริ่ม] -->|ส่ง| B[ตรวจ]\nB --> C; C[จบ]\n")
        self.assertEqual(g["nodes"][0]["label"], "เริ่ม")
        self.assertEqual(g["edges"][0]["source_ref"], "line:3")
        self.assertEqual(g["edges"][0]["kind"], "unspecified")

    def test_mermaid_rejects_unsupported_without_partial_success(self):
        # Unclosed subgraph, nested subgraph, edge chains, directives, HTML, quoted/empty/conflicting labels must still reject.
        for statement in [
            "A --> B --> C",
            "subgraph team",
            "subgraph outer\nsubgraph inner\nA --> B\nend\nend",
            "click A doThing",
            'A["quoted"]',
            "A[<script>x</script>]",
            "A --> B\nstyle A fill:red",
            "end",
            "A[x]\nA[y]",
            "A[ ]",
            "A -->| | B",
        ]:
            with self.subTest(statement=statement), self.assertRaises(cart.InputError):
                cart.parse_mermaid("flowchart LR\n" + statement)

    def test_cli_contract_and_rejections(self):
        with temporary_files() as temporary:
            path = Path(temporary) / "input.txt"
            cases = [
                (json.dumps(graph()), "json", 0),
                ("flowchart LR\nA --> B", "mermaid", 0),
                ('{"nodes":[],"nodes":[]}', "json", 2),
                ('{"value":NaN}', "json", 2),
                ('{"value":Infinity}', "json", 2),
                ("flowchart LR\nA --> B --> C", "mermaid", 2),
                ("x" * (cart.MAX_BYTES + 1), "json", 2),
            ]
            for source, format_name, expected in cases:
                with self.subTest(format=format_name, expected=expected):
                    path.write_text(source, encoding="utf-8")
                    out, err = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = cart.main([str(path), "--format", format_name])
                    self.assertEqual(code, expected)
                    payload = json.loads(out.getvalue() if code == 0 else err.getvalue())
                    self.assertIn("graph" if code == 0 else "error", payload)
            path.write_bytes(b"\xff\xfe")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cart.main([str(path)]), 2)
                self.assertEqual(cart.main([str(path.parent / 'absent.json')]), 2)


if __name__ == "__main__":
    unittest.main()
