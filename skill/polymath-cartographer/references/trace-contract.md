# Recorded trace contract 1.0.0

`compare_trace.py` uses standard-library Python 3.11-compatible syntax and the packaged sibling `analyze_graph.py`. Graph contract 1.0.0 is unchanged. No retrieval, network, package installation, credentials or durable state.

## Invocation

CLI: `python <resolved-script> <graph.json> <trace.json>`.
CSV: append `--csv <observations.csv>`; the trace argument then contains metadata plus the explicit CSV descriptor, with no events field.

For a Python-only interface, set `sys.argv` to those resolved paths/arguments, capture stdout/stderr, call `runpy.run_path(script_path, run_name="__main__")`, catch SystemExit and restore argv in finally, as for the graph helper. Only execute the packaged script; never execute label or source text. The sibling graph module is resolved from `__file__`, so no shell or fixed working directory is required. Use owned request scratch files and preserve originals.

Exit 0 emits a complete ASCII-safe JSON result (decoded Unicode preserved); exit 2 emits `invalid_or_unsupported_input` JSON to stderr and no successful stdout. `not_assessable` with exit 0 means valid input without a sequence model or without observations, not successful process verification. Invalid CLI arguments are argparse usage errors with exit 2, not JSON input errors.

## JSON input

```json
{
  "schema_version": "1.0.0",
  "observation_window": {"start": "2026-10-01T00:00:00Z", "end": "2026-10-24T00:00:00Z"},
  "scope": "Synthetic process v1, sampled cases",
  "coverage": {"status": "unknown", "limitations": ["Logging completeness unknown"]},
  "source_ref": "synthetic-traces-v1",
  "model_ref": "supplied-sequence-model-v1",
  "mapping": {"Receive": "A", "Review": "B", "Deliver": "C"},
  "events": [
    {"event_id": "e1", "case_id": "case1", "activity": "Receive", "order": 0},
    {"event_id": "e2", "case_id": "case1", "activity": "Deliver", "order": 2}
  ]
}
```

All root fields shown are required; no others. Observation start/end are ISO datetimes with timezone, start ≤ end. This is supplied scope metadata, not independently verified provenance. Nonempty bounded scope/source_ref/model_ref, mapping labels and limitations: ≤2000 characters each. Coverage fields: status (`unknown`, `partial`, `declared_complete`) and 1..20 limitations; even declared completeness is only a source assertion.

Mapping: 1..1000 distinct exact activity labels → existing graph node IDs. Multiple labels may explicitly map to one node. No normalization or fuzzy matching. Every event activity needs a mapping.

Events: 0..10,000 objects with event_id, case_id, activity, order; optional timestamp only. Event IDs are globally unique nonblank strings ≤200 characters; case IDs ≤200. Order is a nonnegative integer ≤2^53−1 (booleans/floats reject), unique within a case; gaps are allowed and do not imply missing records. Timestamp, if supplied, is timezone-aware ISO within the declared window; it never determines sequence. At most 1000 cases. Unknown fields, duplicate keys, non-finite numbers, dangling mappings, invalid types and ambiguous order reject the entire input. Empty events are valid but not assessable.

## CSV adapter

Replace events in the metadata above with:

```json
{"csv": {"columns": {"event_id": "ID", "case_id": "Case", "activity": "Activity", "order": "Sequence", "timestamp": "When"}}}
```

This fragment illustrates the replacement field, not a complete request. Timestamp column is optional. Explicit mapped header names ≤200 characters must be distinct; actual headers must be unique. Extra unmapped columns are ignored, but all row widths must match the header. UTF-8/BOM, quoted commas/newlines and Thai/English text are supported. Blank/malformed rows reject; optional timestamp cells may be blank. Order is decimal digits only, without sign, whitespace, exponent, fraction or leading zero except 0. Formulas/text remain inert strings; no spreadsheet execution. Do not pass both JSON events and CSV configuration. CSV descriptor without --csv is invalid.

## Limits and output meaning

Graph ≤1 MiB, 200 nodes/1000 edges per graph contract. Trace JSON, or CSV descriptor plus CSV combined, ≤5 MiB. CLI JSON output ≤5 MiB; fail explicitly rather than truncate. CSV uses the standard parser field-size ceiling in addition to these limits. These are engineering bounds, not coverage measures.

Output returns supplied context/mapping, event/case/adjacency counts, visits for all nodes, consecutive recorded node pairs, declared sequence edge IDs with pair counts and seen flags, scoped discrepancy candidates and limitations. Events are sorted by explicit order within each case, never across cases. Only kind=sequence edges participate. Parallel sequence edges share pair counts and do not establish edge identity.

`comparison_available` is true only with at least one sequence edge and one event. Otherwise status is not_assessable and discrepancy_candidates is empty; recorded visits/adjacency can still be returned. Seen/unseen flags always concern supplied records only. No real-world correctness, mandatory-step violation, duration, capacity, causal or compliance verdict is calculated. A discrepancy candidate means recorded adjacency is absent from the sequence model, not that reality violates a rule.
