# Optional visual brief and post-render review

Use only when the user asks for a new/changed image, diagram or plot. Reading an existing visual does not itself authorize an unnecessary new render. The PaperBanana-inspired planning/styling/critique steps are working perspectives, not separate agents or independent review.

## Choose a real execution route

- Exact quantitative plot or topology: prefer available deterministic plotting/diagram tools when appropriate. Confirm libraries, renderer and Thai/English font support; no package downloads are required by this skill.
- Conceptual illustration: use an actual enabled image-generation capability. The graph script cannot call an image API or Gemini Web.
- Missing capability: deliver a paste-ready brief/prompt or editable source appropriate to the requested task and explicitly state that rendering was not performed. Do not create a fictitious file link.

## Brief

Describe content before aesthetic choices. Keep the user goal and source scope visible.

1. **Intent/type:** source-faithful diagram, quantitative chart, proposed architecture or interpretive metaphor. State which it is.
2. **Content:** essential elements; exact labels, values and units when supported; known uncertainty; what must remain unchanged.
3. **Relations:** each essential connection's endpoints, direction, meaning and conditions. Use an explicit legend rather than inferring semantics solely from line style/color. Separate new/proposed edges from source relationships.
4. **Layout/style:** requested aspect ratio, language, reading order, legible hierarchy, whitespace and useful visual emphasis. Reference images may guide style without copying unrelated content or implying unsupported facts. Scientific pastel styling is an option, not mandatory.
5. **Scope note:** caption/footer for hypothetical or metaphorical content where needed. Do not copy long methodology prose into a diagram as unreadable labels. Preserve the original source separately.

For plots, use only the actual supplied data. Describe x/y/group/facet mappings and expected units. Do not fill missing data from decorative layout or turn a screenshot estimate into an exact table. For illustrations, keep empirical numbers out unless explicitly supported and intentionally represented.

## Before rendering

### Optional governed hand-off

Only for a selected governed one-pager, read [governed-artifact-review.md](governed-artifact-review.md). Carry a selected task-local semantic revision alongside the style brief: audience/job/live or self-standing use, material claim and source locator, existing claim kind, source-supported or unresolved decision status, required qualifier, visual weight, prohibited implication and what must remain unchanged. Unknown values stay unknown. Exact claims and labels are separate from aesthetics; do not silently change either for layout convenience.

Recommendations remain proposed, illustrative outcomes hypothetical, and recorded decisions source-reported with their actual scope. No new approval enum or machine schema is required. Put status/qualifiers on the delivered visual where material, not only in notes or the generation prompt. Precise numbers/plots require real data and appropriate deterministic rendering. Governed fields are not required for ordinary illustrations.

After any revision, use the actual output and review its affected content plus side effects. A generative redraw requires rescanning all material elements/qualifiers even if only one region was requested; a localized native edit requires changed-region inspection and a whole-artifact sanity scan. A successful production or structural check does not authenticate a source or approval.

Review semantic fidelity separately from presentation. Check that new alternatives remain marked proposed, causal links have an explicit basis, quantities and units match, and label density is readable. Do not remove a necessary legend merely to simplify the design. Ask for a key missing detail only if it materially changes the result; otherwise choose reasonable presentation details.

## After rendering

Inspect the actual output only if it is accessible to the host. Compare it with the brief and source:

- Essential elements/connections present; endpoints and arrows in the correct direction.
- Source facts and proposed changes clearly distinct; no invented modules or extra causal links.
- Printed values, scale, units, labels, language and legend correct and readable.
- Composition/aspect ratio and requested style appropriate; no clipping or unwanted captions.

An inspection of the prompt alone is not a review of the image. If the output cannot be viewed, say post-render review was not performed. A model self-check is not independent semantic review or a quantitative accuracy guarantee. Fix material issues through targeted changes and report unresolved defects; no mandatory endless regeneration loop.

A beautiful metaphor can explain a hypothesis without validating it. Do not feed visual polish back into the evidence status of the claim. If the user requests another analysis of the new image, preserve the source/brief/proposed-image lineage.
