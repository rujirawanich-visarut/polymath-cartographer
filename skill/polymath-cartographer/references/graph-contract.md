# Graph contract 2.0.0 — helper release 2.0.1 (also accepts 1.0.0)

Standard-library helper; Python 3.11+ compatible. Input limit: 1 MiB UTF-8, 200 nodes, 1000 edges. Reject duplicate JSON keys, non-finite constants, unknown fields, duplicate IDs, dangling edges and malformed types. No labels or diagram text are executed.

Portability serialization: stdout/stderr JSON uses ASCII escapes for Unicode text so it can be emitted safely even under an ASCII-only host output encoding. JSON parsing restores the original labels/source text.

## JSON input (`schema_version`: `"1.0.0"` or `"2.0.0"`)

The accepted `1.0.0` JSON fields and core structural observations are retained; unknown fields still reject. Release 2.0.1 fixes helper behavior without introducing a new schema. Opt into extensions with `"schema_version": "2.0.0"`:

```json
{
  "schema_version": "2.0.0",
  "analysis_mode": "deductive_chain",
  "flow_threshold": 0.6,
  "nodes": [
    {"id": "Intake", "label": "Intake: cases/minute", "capacity": 1.0},
    {"id": "Review", "label": "Review: cases/minute", "capacity": 0.45},
    {"id": "Dispatch", "label": "Dispatch: cases/minute", "capacity": 1.0}
  ],
  "edges": [
    {"id": "e1", "source": "Intake", "target": "Review", "kind": "information_flow", "capacity": 0.8},
    {"id": "e2", "source": "Review", "target": "Dispatch", "kind": "information_flow", "capacity": 0.8}
  ],
  "entry_nodes": ["Intake"],
  "target_nodes": ["Dispatch"]
}
```

- **Root required:** `schema_version` (`"1.0.0"` or `"2.0.0"`), `nodes`, `edges`.
- **Root optional (`1.0.0` & `2.0.0`):** `entry_nodes`, `target_nodes`.
- **Root optional (`2.0.0` only):** `analysis_mode` (`"system_dynamics"` default | `"deductive_chain"`), `flow_threshold` (finite number > 0).
- **Node required:** `id` (`[A-Za-z_][A-Za-z0-9_-]{0,63}`).
- **Node optional (`1.0.0` & `2.0.0`):** `label`, `source_ref`, `cluster` (nonempty strings <= 2000 chars), `parent` (existing node ID, acyclic).
- **Node optional (`2.0.0` only):** `capacity` (finite number > 0, not bool), `step_score` (finite number in `[0.0, 1.0]`, not bool).
- **Edge required:** `id`, `source`, `target`.
- **Edge optional (`1.0.0` & `2.0.0`):** `kind` (`sequence`, `dependency`, `information_flow`, `causal`, `unspecified`), `sign` (`+` or `-`, causal only), `label`, `source_ref`.
- **Edge optional (`2.0.0` only):** `capacity` (finite number > 0, not bool).

## Computed scope & v2.0.0 extensions

1. **Core structural observations (`1.0.0` & `2.0.0`):** normalized graph; declared hierarchy/clusters; weak and strongly connected components (Tarjan SCC); cyclic components; orphans; sinks; degree centrality; condensation DAG layers; intermediate-node cuts and unreachable declared pairs.
2. **Deductive vs. System Dynamics cycle handling (`2.0.0`):**
   - `system_dynamics` (default): classifies simple fully signed causal cycles as `reinforcing_candidate` / `balancing_candidate`; all other cycles stay `unclassified`.
   - `deductive_chain`: flags any cycle as `circular_tautology_candidate` via Tarjan SCC and reports `is_acyclic_dag` plus deterministic Kahn `topological_order` (empty if cyclic).
3. **Optional Weighted Flow & Min-Cut (`2.0.0`):** runs node-splitting Edmonds-Karp ONLY when `entry_nodes`, `target_nodes`, and at least one `capacity` are explicitly supplied. Uncapacitated nodes/edges are treated as unbounded (never invented); if an uncapacitated path connects entry to target, status is `"unbounded"`. Never authenticates real-world capacities or operational SPOFs.
4. **Optional Min-Form Weakest-Link Chain (`2.0.0`):** runs ONLY when at least one node supplies `step_score`. Reports `min_score`, `weakest_nodes`, `scored_node_count`, and `unscored_node_count` (unscored nodes stay unassessed rather than defaulting to `1.0`).

### Interpretation and numeric policy

- Declare capacity meaning and a common unit in the task context/labels (for the example: synthetic cases/minute). Do not add undeclared JSON fields. Capacities must be comparable; this helper cannot verify units, measured availability or whether paths share an omitted resource. Pair results are independent entry-to-target calculations, not simultaneous multi-source throughput.
- Max flow is a throughput calculation on supplied annotations, not a probability, confidence score, evidence strength, causal proof or approval. Missing capacities use an unbounded modeling assumption; `status: "unbounded"` does not establish unlimited real-world capacity.
- `min_form_chain_analysis` keeps its existing field name for compatibility. It takes the minimum across **all scored nodes**, including disconnected nodes and alternative branches. It neither selects a required path nor combines probabilities. Record the meaning/basis of user-supplied ratings separately; an unscored node is unassessed. The example's readiness ratings are illustrative annotations, not inferred measurements or evidence scores.
- `circular_tautology_candidate` means a cycle was found in a declared deductive graph. A genuine reasoning loop, iterative method or mistaken edge is an alternative explanation. An acyclic graph may still contain invalid inference steps. No propositional or causal validity checker is implemented.
- Capacity/threshold inputs are positive finite integers or binary64-range floats; booleans reject. CLI fractional JSON literals first undergo standard Python JSON binary64 parsing. Residual calculations then use exact standard-library `Fraction` values from the normalized numbers' decimal renderings. Arbitrary precision of the original JSON literal is not promised.
- No fixed absolute epsilon erases positive capacity. Threshold comparisons use the rational result **before** conversion for output. `max_flow` is exported as a finite JSON float without six-decimal truncation; final binary64 rounding remains possible. A computed total outside finite binary64 output range rejects with exit 2. JSON size/node/edge limits above still apply.

## Mermaid subset (v2.0.0)

```text
flowchart LR
subgraph Review_Team[Review Team]
A([Intake]) --> B{Check}
B -.->|needs evidence| C((Hold))
end
B -->|ready| D[Draft]
```

- **Header:** `flowchart` or `graph` with `TD`/`TB`/`BT`/`LR`/`RL`. One statement per line or semicolon-separated. Blank lines and `%%` comments ignored.
- **Node shapes:** `A[rect]`, `A(round)`, `A([stadium])`, `A{diamond}`, `A((circle))`, or bare `A`. Plain square-bracket labels retain support for parentheses/braces, e.g. `A[Review (Finance)]`. Other shapes exclude brackets/braces/parentheses inside labels. All labels must be nonempty and exclude semicolons, pipes, quotes, backticks, `<`, and `>`; square-bracket labels also exclude literal square brackets.
- **Directed edges:** `A --> B`, `A -->|plain label| B`, `A -.-> B`, `A -.->|plain label| B`. All Mermaid edges remain `kind: "unspecified"`; labels never silently establish causation.
- **Flat subgraphs:** `subgraph <id>` or `subgraph <id>[label]` closed by `end`. New nodes and explicit declarations establish membership. Bare references to existing nodes in edges preserve their previous membership (or lack of membership); they can connect different groups. Explicitly declaring an already grouped node in another group rejects. Output `cluster` retains the declared label, or the ID when no label exists. Distinct IDs with identical output labels reject as ambiguous rather than silently merging; use unique labels or explicit JSON clusters. Repeated subgraph IDs reject.
- Nested subgraphs, unclosed `subgraph`, orphan `end`, edge chains (`A --> B --> C`), `style`/`click`/HTML/quoted labels, and conflicting explicit labels reject cleanly (`exit 2`). This remains a bounded subset, not a general Mermaid renderer.

## Scope

Image/text reconstruction is a proposed skill-level interpretation, not implemented OCR. CLI output is structural; the skill generates semantic reports, alternatives and Oracle questions. The helper performs no network access, external writes, approval or automatic graph revision.
