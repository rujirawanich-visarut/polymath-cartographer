# Synthetic Evidence Explorer examples

These invented excerpts and source handles demonstrate reasoning, not real citations or actual tool invocations. Never reuse these handles as live evidence.

## Survey investigation that changes the interpretation

Input: chart labels a software skill down 4 percentage points. User asks whether demand for developers fell.
Synthetic retrieved methodology excerpt (source S1, excerpt only): respondents could select up to five priority skills; no hiring totals collected. Synthetic secondary commentary S2 interprets it as job losses, without additional data.

Example response: “The chart measures priority mentions, not developer hiring. The methodology excerpt supports that narrower interpretation; it does not establish a fall in job demand. S2's job-loss interpretation goes beyond the supplied measurement. To answer the employment question, we need hiring or vacancy evidence for the relevant period.”

In a live task replace S1/S2 with actual returned locators and inspected scope. Do not claim the excerpt is a fully inspected report or infer exact forced choice or unchanged respondent cohorts.

## Diagram, SOP and recorded events

Use [sequence-model.json](sequence-model.json) and [recorded-trace.json](recorded-trace.json), both synthetic. The first depicts Receive→Review→Deliver. A fictional SOP says review is required; the sampled observations record Receive then Deliver and disclose uncertain review logging.

Actual helper invocation on these supplied files returns A/C recorded adjacency, B visits=0, both modeled sequence edges unseen in the supplied records, and an A/C discrepancy candidate. This does not establish bypass or a control breach. A useful response asks whether review events are captured and whether the SOP/model versions apply to these cases; it distinguishes the SOP's requirement from the trace's coverage.

## Ambiguous or inaccessible evidence

Synthetic retrieval returns a snippet about “Review”, but the underlying document cannot be opened. A CSV activity label “Check” might refer to Review or a separate quality step. Do not pick a node for convenience or claim the document was inspected. Give a provisional description, retain the mapping ambiguity and request the one definition/excerpt that would resolve it. Do not run the helper with guessed mappings and present its counts as observed workflow truth.

## No research needed

User asks for a playful interpretation of a supplied conceptual picture. Discuss visible motifs and bounded interpretations without searching internal documents or generating a process comparison. New tools should not turn every conversation into an audit.
