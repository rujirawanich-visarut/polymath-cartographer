"""Positive & negative falsification tests for Polymath Cartographer v2.0.0 extensions."""
import importlib.util
import json
from pathlib import Path
import unittest

RELEASE = Path(__file__).resolve().parents[2]
SKILL = RELEASE / "skill/polymath-cartographer"
MODULE = SKILL / "scripts/analyze_graph.py"
spec = importlib.util.spec_from_file_location("cartographer_v2", MODULE)
cart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cart)


class V2ExtensionsTests(unittest.TestCase):
    def test_deductive_chain_flags_cycle_as_circular_tautology_candidate(self):
        g = {
            "schema_version": "2.0.0",
            "analysis_mode": "deductive_chain",
            "nodes": [{"id": "P"}, {"id": "Q"}, {"id": "R"}],
            "edges": [
                {"id": "e1", "source": "P", "target": "Q", "kind": "causal", "sign": "+"},
                {"id": "e2", "source": "Q", "target": "R", "kind": "causal", "sign": "+"},
                {"id": "e3", "source": "R", "target": "P", "kind": "causal", "sign": "+"},
            ],
        }
        obs = cart.analyze(g)["structural_observations"]
        self.assertFalse(obs["is_acyclic_dag"])
        self.assertEqual(obs["topological_order"], [])
        self.assertEqual(obs["cyclic_components"][0]["classification"], "circular_tautology_candidate")

    def test_system_dynamics_preserves_signed_causal_cycle_classification(self):
        g = {
            "schema_version": "2.0.0",
            "analysis_mode": "system_dynamics",
            "nodes": [{"id": "A"}, {"id": "B"}],
            "edges": [
                {"id": "e1", "source": "A", "target": "B", "kind": "causal", "sign": "+"},
                {"id": "e2", "source": "B", "target": "A", "kind": "causal", "sign": "-"},
            ],
        }
        obs = cart.analyze(g)["structural_observations"]
        self.assertFalse(obs["is_acyclic_dag"])
        self.assertEqual(obs["cyclic_components"][0]["classification"], "balancing_candidate")

    def test_weighted_flow_node_and_edge_min_cut_and_threshold(self):
        example = json.loads((SKILL / "examples/weighted-dag-review.json").read_text(encoding="utf-8"))
        out = cart.analyze(example)
        obs = out["structural_observations"]
        self.assertTrue(obs["is_acyclic_dag"])
        self.assertEqual(obs["topological_order"], ["Intake", "LaneA", "LaneB", "Dispatch"])

        wf = obs["weighted_flow_analysis"]
        self.assertTrue(wf["available"])
        pair = wf["pairs"][0]
        # LaneA cap=0.4, LaneB cap=0.15 => MaxFlow = 0.55 < flow_threshold 0.6
        self.assertEqual(pair["status"], "computed")
        self.assertAlmostEqual(pair["max_flow"], 0.55, places=6)
        self.assertEqual(pair["min_cut_nodes"], ["LaneA", "LaneB"])
        self.assertTrue(pair["below_threshold"])

        # Min-form weakest link catches LaneB (0.20) even though Intake/LaneA/Dispatch are >= 0.85
        mf = obs["min_form_chain_analysis"]
        self.assertTrue(mf["available"])
        self.assertAlmostEqual(mf["min_score"], 0.20, places=6)
        self.assertEqual(mf["weakest_nodes"], ["LaneB"])
        self.assertEqual(mf["scored_node_count"], 4)
        self.assertEqual(mf["unscored_node_count"], 0)

    def test_weighted_flow_reports_unbounded_when_uncapacitated_bypass_exists(self):
        g = {
            "schema_version": "2.0.0",
            "nodes": [{"id": "S"}, {"id": "CapNode", "capacity": 0.5}, {"id": "Bypass"}, {"id": "T"}],
            "edges": [
                {"id": "e1", "source": "S", "target": "CapNode"},
                {"id": "e2", "source": "CapNode", "target": "T"},
                {"id": "e3", "source": "S", "target": "Bypass"},
                {"id": "e4", "source": "Bypass", "target": "T"},
            ],
            "entry_nodes": ["S"],
            "target_nodes": ["T"],
        }
        wf = cart.analyze(g)["structural_observations"]["weighted_flow_analysis"]
        self.assertTrue(wf["available"])
        self.assertEqual(wf["pairs"][0]["status"], "unbounded")
        self.assertIsNone(wf["pairs"][0]["max_flow"])

    def test_unscored_nodes_are_counted_not_defaulted_to_one(self):
        g = {
            "schema_version": "2.0.0",
            "nodes": [
                {"id": "A", "step_score": 0.9},
                {"id": "B", "step_score": 0.0},
                {"id": "C"},
            ],
            "edges": [{"id": "e1", "source": "A", "target": "B"}, {"id": "e2", "source": "B", "target": "C"}],
        }
        mf = cart.analyze(g)["structural_observations"]["min_form_chain_analysis"]
        self.assertTrue(mf["available"])
        self.assertEqual(mf["min_score"], 0.0)
        self.assertEqual(mf["weakest_nodes"], ["B"])
        self.assertEqual(mf["scored_node_count"], 2)
        self.assertEqual(mf["unscored_node_count"], 1)

    def test_invalid_v2_capacities_scores_and_modes_reject(self):
        base = {
            "schema_version": "2.0.0",
            "nodes": [{"id": "A"}, {"id": "B"}],
            "edges": [{"id": "e1", "source": "A", "target": "B"}],
        }
        bad_cases = [
            {**base, "analysis_mode": "magic_oracle"},
            {**base, "flow_threshold": 0},
            {**base, "flow_threshold": True},
            {**base, "nodes": [{"id": "A", "capacity": -1.0}, {"id": "B"}]},
            {**base, "nodes": [{"id": "A", "capacity": True}, {"id": "B"}]},
            {**base, "nodes": [{"id": "A", "step_score": 1.2}, {"id": "B"}]},
            {**base, "nodes": [{"id": "A", "step_score": -0.1}, {"id": "B"}]},
            {**base, "nodes": [{"id": "A", "step_score": False}, {"id": "B"}]},
            {**base, "edges": [{"id": "e1", "source": "A", "target": "B", "capacity": 0}]},
        ]
        for idx, payload in enumerate(bad_cases):
            with self.subTest(idx=idx), self.assertRaises(cart.InputError):
                cart.analyze(payload)

    def test_extended_mermaid_shapes_dotted_arrows_and_flat_subgraph(self):
        mermaid = (
            "flowchart TD\n"
            "subgraph Review_Team[ทีมตรวจ]\n"
            "A([รับคำขอ]) --> B{ตรวจเงื่อนไข}\n"
            "B -.->|ยังไม่ชัด| C((พักไว้ก่อน))\n"
            "end\n"
            "B -->|พร้อม| D(ส่งต่อ)\n"
        )
        g = cart.parse_mermaid(mermaid)
        by_id = {n["id"]: n for n in g["nodes"]}
        self.assertEqual(by_id["A"]["label"], "รับคำขอ")
        self.assertEqual(by_id["B"]["label"], "ตรวจเงื่อนไข")
        self.assertEqual(by_id["C"]["label"], "พักไว้ก่อน")
        self.assertEqual(by_id["D"]["label"], "ส่งต่อ")
        self.assertEqual(by_id["A"]["cluster"], "ทีมตรวจ")
        self.assertEqual(by_id["C"]["cluster"], "ทีมตรวจ")
        self.assertNotIn("cluster", by_id["D"])
        self.assertEqual(len(g["edges"]), 3)
        self.assertTrue(all(e["kind"] == "unspecified" for e in g["edges"]))

    def test_author_side_eval_battery_exists_outside_runtime_skill(self):
        self.assertTrue((RELEASE / "qa/eval/red-teaming-stress-battery.md").is_file())
        self.assertFalse((SKILL / "red-teaming-stress-battery.md").exists())
        self.assertFalse((SKILL / "references/red-teaming-stress-battery.md").exists())


if __name__ == "__main__":
    unittest.main()
