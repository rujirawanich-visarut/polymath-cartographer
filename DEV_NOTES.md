# Cartographer 2.0.1 engineering notes

## Patch from 2.0.0 (2026-12-05)

The user-supplied 2.0.0 archive is retained unchanged. `qa/source-baseline.json`
records its hash; this directory is the editable patch source. The inner skill ZIP
is generated from `skill/polymath-cartographer/`. No installed skill is updated.

- Weighted residual calculations use standard-library Fraction arithmetic from
  normalized numeric decimal renderings, without a fixed epsilon. Threshold checks
  precede float export; max_flow no longer truncates to six decimal places.
  Oversize input integers/output totals reject with a scoped error. The numeric
  policy documents the CLI's initial binary64 parsing and final output rounding.
- Mermaid square-bracket labels regain parentheses/braces. Bare references across
  groups preserve ownership; conflicting declarations, repeated IDs and ambiguous
  same-label groups reject. The helper remains a deliberately limited parser.
- Trace helper module names are keyed by resolved source path, with source checks,
  preregistration and failed-import cleanup. Independent copies can coexist in one
  Python session. Restart/reload after replacing files in the same installed path.
- Graph reasoning boundaries now explicitly separate throughput from confidence,
  all-node rating summaries from path reliability, and cycles/DAGs from validity.
  The weighted fixture now describes synthetic cases/minute and illustrative
  station readiness ratings, rather than capacities assigned to rumors.
- All eight semantic probes are revised to permit evidence-grounded alternatives
  and missing-evidence answers. They prescribe no unavailable solver, persistent
  graph memory, operational trip or infinite-duration test. They remain NOT_RUN.
- Diagnostic Lenses, the Matrix, other modes, notices and optional routing are
  preserved. The combined 1.3.0 instructions are inherited unchanged, not promoted
  as the latest instruction set. No claim of universal/sibling compatibility is made.

See `qa/verification.json` for measured local results and comparison scope.
`qa/diffs/` records changes relative to 2.0.0; the developer tests are not model trials.

## Retained 2.0.0 design history (claims bounded by current QA)

The 2.0.0 design selectively extended the `1.4.0` package with pure-stdlib diagnostic capabilities, retaining the Graph / Chart / Metaphor / Mixed, Presentation-Pack, Governed Artifact Review, Evidence Explorer and Trace Comparison modes. Local QA does not establish production readiness or complete semantic compatibility.

## What changed from 1.4.0 -> 2.0.0

1. **`scripts/analyze_graph.py` (100% Python 3.11+ stdlib; zero `numpy`):**
   - Retains `schema_version: "1.0.0"` validation and core structural outputs; 512 small graphs are checked by oracle and baseline comparison.
   - Adds opt-in `schema_version: "2.0.0"` fields:
     - `analysis_mode`: `"system_dynamics"` (default, preserves reinforcing/balancing causal cycle classification) or `"deductive_chain"` (flags any Tarjan SCC cycle as `circular_tautology_candidate` and emits `is_acyclic_dag` + deterministic Kahn `topological_order`). Replaces O(n^4) numpy nilpotency/eigenvalue checks with exact O(V+E) stdlib graph algorithms.
     - Optional node-splitting Edmonds-Karp `weighted_flow_analysis` (runs ONLY when `entry_nodes`, `target_nodes`, and at least one explicit `capacity > 0` are supplied; uncapacitated paths report `status: "unbounded"` rather than inventing numbers).
     - Optional `min_form_chain_analysis` (runs ONLY when node `step_score` in `[0.0, 1.0]` is supplied; reports `min_score`, `weakest_nodes`, `scored_node_count`, and `unscored_node_count` without defaulting unscored nodes to `1.0`).
   - Extends `parse_mermaid` cleanly to support `A(round)`, `A([stadium])`, `A{diamond}`, `A((circle))`, dotted arrows `-.->`, and flat `subgraph ... end` cluster blocks, while continuing to reject unclosed/nested subgraphs, edge chains, directives, HTML/XML, quotes, and conflicting labels.
2. **`scripts/compare_trace.py`:**
   - Preserves `trace_contract: "1.0.0"` intact and registers `cartographer_graph_helper` in `sys.modules` prior to `exec_module` for Python 3.12+ safety.
3. **`references/diagnostic-lenses.md` (new optional Tier-3 reference) & `SKILL.md`:**
   - Distills Rivers & Dams, Hour Glass Pinch Point, Market-in-the-Gap, Beliefs Audit, SIT 4 operators, Apollo-13 constraint redesign, 1-Year Premortem, Reverse Pilot, External Reality Collision Gate, and 3-5 loop cap as strictly optional heuristics (direct tasks bypass them).
   - Tightens `SKILL.md` discovery description with explicit negative routing boundaries and fixes lingering `"actual Copilot tool access"` -> `"actual host tool access"`.
   - Adds `examples/weighted-dag-review.json` and updates `references/graph-contract.md` to `2.0.0`.
4. **QA & Author-Side Eval (`qa/`):**
   - Places the 8 red-teaming scenarios in `qa/eval/red-teaming-stress-battery.md` (author-side only, revised in 2.0.1 and excluded from runtime skill and Copilot ZIP).
   - Fixes `qa/tests/test_copilot_portability.py` to be 100% cross-platform (no hardcoded Windows workspace paths, ignores `__pycache__`).
   - Adds `qa/tests/test_v2_extensions.py` and unified diffs under `qa/diffs/`.

## Deliberately excluded from portable v2.0.0

- `numpy` matrix-power nilpotency / eigenvalue checks (superseded by exact O(V+E) Tarjan SCC + Kahn topological sort).
- Hardcoded `z3-solver` / `langgraph` runtime dependencies (belong in an optional standalone experimental service, not a portable skill).
- Mandatory 7-stage / 5-section ceremony on every turn (conflicts with direct-first restraint).
- Literal SCM backdoor prose-stripping claims without supplied statistical tables.
