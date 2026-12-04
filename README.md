<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Polymath Cartographer v2.0.1

**Cognitive Transducer & Structural Reasoning Engine** — *Visualization is not the endpoint; visualization is where reasoning becomes visible enough to challenge itself.*

![Polymath Cartographer v2.0.1 Architecture](docs/assets/polymath-cartographer-architecture.png)

**Polymath Cartographer** is a standalone, **100% Python 3.11+ standard-library** (zero external dependencies) diagnostic skill and graph/trace engine. It turns externalized artifacts—diagrams, Mermaid flowcharts, causal graphs, statistical charts, presentation packs, and recorded event logs—into inspectable structural findings, evidence gaps, alternative topologies, and falsifiable questions.

---

## Positioning: What Can Polymath Cartographer Be a Foundation For?

Polymath Cartographer is deliberately scoped as a **Cognitive Transducer & Structural Reasoning Kernel** (not a hosted service, autonomous approval engine, or persistent memory store). Within that honest boundary, it serves as a reusable foundation for four system classes:

1. **Decoupled Structural Critic & Reality-Collision Gate for Self-Evolving Agents**
   - Text-only agent self-reflection suffers from *Fluency Illusion* and *Circular Tautology*.
   - Cartographer plugs into an agent's `Act → Reflect → Revise` loop as an external structural critic: verifying `deductive_chain` acyclicity (Tarjan SCC + Kahn topological sort), exact `Fraction` weighted min-cut bottlenecks, weakest-link (`min_form`) ratings, and colliding idealized process graphs against real event logs (`compare_trace.py`).
2. **Canonical Multi-Platform Skill Core**
   - Ships with zero external pip dependencies (`69/69` cross-platform local QA tests) and binds cleanly across **Microsoft 365 Copilot Agent Builder**, **Codex**, **Antigravity**, and custom Python runtimes.
3. **Enterprise Architecture, Process & Presentation-Pack Review Engine**
   - Handles four explicit input modes (**Graph**, **Chart**, **Metaphor**, **Mixed**), layered presentation-pack reviews, governed artifact checks, and optional diagnostic lenses (*Rivers & Dams*, *Hour Glass Pinch Point*, *Market-in-the-Gap*, *SIT 4 Operators*, *Apollo-13 inside-the-box redesign*, *1-Year Premortem*, and *Reverse Pilot*).
4. **Epistemic Bridge Between Work-as-Imagined and Work-as-Recorded**
   - Keeps source assertions, computed structure, bounded inferences, hypotheses, and unknowns strictly separate so human decision-makers revise models from field evidence rather than polished prose.

---

## Companion Ecosystem (Repositories Using Polymath Cartographer)

Polymath Cartographer acts as the shared structural/epistemic reasoning substrate across companion harnesses:

- **[FDE-Companion-AI](https://github.com/rujirawanich-visarut/FDE-Companion-AI)** — Portable Forward-Deployed Engineering companion harness for bringing work knowledge into design and letting field evidence change the design.
- **[AI-powered-knowledge-curation](https://github.com/rujirawanich-visarut/AI-powered-knowledge-curation)** — Portable Knowledge Curation harness for reading AARs/narratives, developing Conditional Knowledge Cards (`KC-*`), and scoping Procedural Knowledge Guides (`PROC-*`).

---

## Key Capabilities in v2.0.1

| Component | Path | What It Does |
|---|---|---|
| **Graph Structure Engine** | `skill/polymath-cartographer/scripts/analyze_graph.py` | 100% stdlib (`schema_version`: `"1.0.0"` & opt-in `"2.0.0"`). Tarjan SCC, Kahn topological sort, `system_dynamics` vs `deductive_chain` cycle handling, exact `fractions.Fraction` node-splitting Edmonds-Karp weighted Max-Flow Min-Cut (no fixed float epsilon), `min_form` weakest-link rating summaries, and safe Mermaid subset (`[]`, `()`, `([])`, `{}`, `(())`, `-->`, `-.->`, flat `subgraph ... end`). |
| **Model-vs-Trace Collision Engine** | `skill/polymath-cartographer/scripts/compare_trace.py` | Compares declared sequence models (`Work-as-Imagined`) against JSON/CSV operational event logs (`Work-as-Recorded`), surfacing `discrepancy_candidates` and unseen edges while preserving `coverage.limitations` and observation windows. |
| **Skill Contract & Lenses** | `skill/polymath-cartographer/SKILL.md` & `references/` | Progressive-disclosure instructions (`< 20,000` chars) with 12 conditional references (`graph-contract.md`, `trace-contract.md`, `diagnostic-lenses.md`, `cross-domain-relational-matrix.md`, `presentation-pack-analysis.md`, `governed-artifact-review.md`, etc.). |
| **Copilot Runtime Bundle** | `skill_zips/polymath-cartographer-2.0.1-copilot.zip` | Ready-to-upload Copilot Agent Builder skill ZIP (`SKILL.md` at root, zero `qa/` or `eval/` files). |
| **Author-Side QA & Eval** | `qa/tests/` & `qa/eval/red-teaming-stress-battery.md` | 69 automated deterministic tests (including 512-graph Floyd-Warshall & weighted cut-enumeration oracles) plus 8 author-side semantic stress-test probes (`AUTHORED_NOT_EXECUTED`, excluded from runtime bundles). |

---

## Quickstart

Requires **Python 3.11+** (standard library only — no `pip install` required):

```bash
# 1. Analyze a schema 1.0.0 graph or Mermaid flowchart
python3 -B skill/polymath-cartographer/scripts/analyze_graph.py \
  skill/polymath-cartographer/examples/graph-review.json --format json

# 2. Analyze an opt-in schema 2.0.0 weighted DAG (exact Fraction min-cut + min-form summary)
python3 -B skill/polymath-cartographer/scripts/analyze_graph.py \
  skill/polymath-cartographer/examples/weighted-dag-review.json --format json

# 3. Compare a declared sequence model against recorded event traces
python3 -B skill/polymath-cartographer/scripts/compare_trace.py \
  skill/polymath-cartographer/examples/sequence-model.json \
  skill/polymath-cartographer/examples/recorded-trace.json

# 4. Run the full local QA suite (69 tests)
python3 -B -m unittest discover -s qa/tests -v
```

### Host Integration
- **Microsoft 365 Copilot Agent Builder:** Upload `skill_zips/polymath-cartographer-2.0.1-copilot.zip` (see [DEPLOYMENT.md](DEPLOYMENT.md)). Do not upload `qa/` or manifests as runtime knowledge.
- **Codex / Antigravity:** Copy `skill/polymath-cartographer/` into `.agents/skills/polymath-cartographer/` inside your workspace.

---

## Verification Status (Honest Boundary)

- **Verified locally (Linux Python 3.12 & Windows Python 3.13):**
  - `python3 -B -m unittest discover -s qa/tests -v`: **69/69 PASS** (`test_copilot_portability.py`, `test_graph_regression.py`, `test_trace_comparison.py`, `test_v2_extensions.py`, `test_patch_regressions.py`)
  - Pure Python 3.11+ standard-library AST guard verified on both runtime helpers (`0` third-party imports)
  - Bounded timing probe (`200` nodes, `199` edges): `~0.028s`
- **Not established by local QA:**
  - Live fresh-session discovery, tool execution, or semantic quality in Copilot, Codex, or Antigravity (`qa/eval/red-teaming-stress-battery.md` remains `AUTHORED_NOT_EXECUTED`).
  - Evidence authentication, operational approval, or real-world causal proof (structural outputs remain scoped to supplied inputs).

---

## Attribution and licensing

- The runtime skill contracts, helper scripts, tests, and evaluation probes use **AGPL-3.0-only**; designated explanatory documentation and architecture visuals use **CC-BY-SA-4.0**. This is a split by file function matching [FDE-Companion-AI](https://github.com/rujirawanich-visarut/FDE-Companion-AI), not an `AGPL OR CC` choice for every file. See [LICENSE.md](LICENSE.md), [license-map.json](license-map.json), and the full texts in `LICENSES/`.
- Identified incorporated MIT visual-planning material retains its original notice in [NOTICE.txt](NOTICE.txt) and [skill/polymath-cartographer/NOTICE.txt](skill/polymath-cartographer/NOTICE.txt).
- See [DEV_NOTES.md](DEV_NOTES.md) for the complete `1.4.0 → 2.0.0 → 2.0.1` engineering log and deliberate scope boundaries. No employer, platform vendor, or model-provider affiliation or endorsement is asserted.
