# Compare a representation with evidence

Keep three layers distinct: (1) what the supplied representation depicts, (2) what documents prescribe or people report, (3) what operational observations record. Policy states intended behavior; it does not prove execution. Logs are observations within supplied coverage, not an exhaustive picture of work. Neither automatically wins a disagreement.

Align identifiers, mapping rationale, process version, effective dates, time window, unit of observation, organizational scope and definitions. Similar labels do not prove the same entity. Unknown or ambiguous mappings remain unresolved; do not pick one just to run a helper. Use only the minimum relevant enterprise material exposed by the current user's retrieval. Retain source and proposed graphs separately.

Use a small table when it helps:

| Representation claim/ref | Evidence and actual locator | Comparable scope? | Finding and limitation | Next check |
| --- | --- | --- | --- | --- |

Describe findings as supported within inspected scope, discrepancy within comparable evidence, partial/ambiguous alignment, or not assessable. These are descriptive judgments with their rationale, not model-certified PASS or automatic compliance approval. Do not use citation/keyword counts as truth scores.

For charts compare actual measures, definitions, denominators, cohorts and observation dates, following [chart-analysis.md](chart-analysis.md). Do not force numerical charts into process traces. Metaphors may be informed by external context but do not become empirically measured topology.

## Optional recorded-trace calculation

Only when supplied observations have explicit case/order/mapping information, read [trace-contract.md](trace-contract.md). Prepare graph JSON and trace JSON (or CSV plus its descriptor) in an owned scratch directory. Explain proposed mappings; uncertain mappings must be resolved before claiming a comparison. The trace helper does no OCR, search, document interpretation, fuzzy name matching or case reconstruction.

Locate `scripts/compare_trace.py` relative to the actual skill resource. Run with the available Python interface; no fixed machine path or shell is assumed. CLI and `runpy` paths are documented in the contract. Report actual exit/result; if unavailable, continue a bounded document-level comparison without simulated counts. Script failure does not block safe explanation.

Graph edges must explicitly be `sequence` for process comparison. Mermaid edges are unspecified; do not relabel them to obtain a result unless the source/user supports that interpretation, saved as a separate proposed graph. A dependency/information/causal connection is not a recorded process transition.

Example: A→B→C model and A→C recorded trace. Report that B is not recorded in those supplied cases and A/C are consecutive recorded observations. It might reflect omitted logging, parallel work, process/version mismatch or a bypass; inspect logging coverage and applicability before selecting an explanation. Never assert a mandatory step was skipped, a person failed, or a control passed from adjacency alone.

Parallel model edges share node-pair counts; the calculation cannot identify which edge occurred. Timestamps never replace explicit event order. Different cases are never joined. No inference of capacity, waiting time, causal impact, missing employees, operational bottlenecks or company-wide conformance is supported by these counts.

## Natural response

Lead with the useful finding, then decisive evidence and its limit, a plausible competing explanation and next check. Show enough provenance for inspection without imposing a ledger/intake form. If evidence changes the interpretation, say so plainly. Avoid expanding a brief question into a full report unless useful or requested.
