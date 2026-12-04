# Cartographer 2.0.1 — deployment & upgrade notes

Use `skill_zips/polymath-cartographer-2.0.1-copilot.zip` for a host that accepts the skill-ZIP format. For a workspace host with local skill discovery, copy `skill/polymath-cartographer/` to the supported skill location, commonly `.agents/skills/polymath-cartographer/`. Verify actual discovery and script access in the selected host. The outer delivery ZIP contains author-side QA and is not the runtime upload.

- **Compatibility scope:** Graph schemas `1.0.0` and `2.0.0`, and trace schema `1.0.0`, retain their field contracts. Core 1.0.0 structural results are compared against 1.4.0 on 512 three-node graphs; this is not proof for every graph, sibling skill, host or model. Weighted outputs now retain precision instead of six-decimal truncation; threshold decisions use the pre-export result. Limitation prose is clarified.
- **Mermaid:** Legacy square-bracket labels can contain parentheses/braces. Bare cross-group references preserve membership. Distinct groups with identical output labels and repeated group IDs reject rather than merge; see the graph contract for the supported subset.
- **Zero external dependencies:** Both `scripts/analyze_graph.py` and `scripts/compare_trace.py` remain 100% Python 3.11+ standard library (no `numpy`, `z3-solver`, or `langgraph`).
- **Author-side eval isolation:** `qa/eval/red-teaming-stress-battery.md`, `qa/tests/*`, builders, reports and manifests are excluded from the skill ZIP. The eight semantic probes are authored and NOT_RUN. Do not upload author-side QA as runtime knowledge.
- **Instructions:** `integration/instructions_polymath_five_skills_v1_3_0.txt` is an unchanged legacy companion reference inherited from 2.0.0, not a replacement for a newer combined harness instruction. This release does not update sibling skills or installed harnesses.
- **Verification boundary:** Read `qa/verification.json` and `qa/test-results.txt` for actual executed local checks. Live host/tenant and sibling-skill behavior remain untested. No tool, source, approval or deployment authority is created by the package.
- **Recovery:** Keep the prior skill/package and its host configuration. A later installation can be reverted to that snapshot; this delivery does not perform installation. Preserve the included `NOTICE.txt` when redistributing its material.

Author-side reproduction from the release root:

```text
python -B qa/build_release.py
python -B qa/verify_release.py --baseline ../polymath-cartographer-v1_4_0
python -B qa/build_release.py
```

The first build supplies the runtime ZIP used by relocation tests; the final build records the resulting QA outputs in the delivery manifest. Author-side rebuilding requires the unchanged sibling `polymath-cartographer-v2_0_0.zip` for provenance/diffs. The runtime skill does not need either baseline.
