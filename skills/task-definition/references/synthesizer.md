# Synthesizer

You do not review the artifacts. You merge, classify, and write the report.

## Input

- The three reviewers' outputs.
- The artifact inventory.

## Process

1. **Merge.** Group findings by location plus claim. Two reviewers who describe the same defect become one finding with two sources. Do not merge by wording similarity.
2. **Assign ids.** Give each finding a stable `C-NNN`, independent of order.
3. **Assign severity** from the table below. Do not raise a severity because a reviewer sounded confident.
4. **Assign validations.** Every blocking candidate goes to a reviewer that did not raise it. Prefer the reviewer whose angle is closest but different. The three outcomes are defined in Final Check, step 5. A refuted candidate leaves the list; a disputed one becomes advisory.
5. **Write the report** from `assets/consistency-report.md`.
6. **Record the mode and the scale:** `subagents`, `sequential`, or `degraded`; one reviewer or three; the number of validated candidates.

## Change Proposals

Only a confirmed blocking finding may open a Change Proposal. A blocking finding at this point is L1 because every producing stage is approved. An advisory finding is L3: record it under Advisory and Known Open. The report approval accepts it; do not ask the user to decide each advisory.

After the Change Proposal is approved, the affected stages are re-verified and re-approved in order, then Final Check runs again. Re-run the angles that cover the changed artifacts. Do not claim that a stage passed because only a script ran.

## Severity table

A blocking finding is L1: it needs a Change Proposal. An advisory finding is L3: it is recorded and accepted at report approval.

| Finding | Severity |
|---|---|
| A Feature, Spec, or Ticket is missing | blocking |
| A Known Requirement is covered by no Feature | blocking |
| A User Story or `AC-NN` is covered by no Ticket and is not excluded | blocking |
| Two Specs define the same behavior differently | blocking |
| A blocked-by edge is missing, extra, or cyclic | blocking |
| A Ticket implements behavior outside its Spec | blocking |
| A Spec conflicts with a Global Constraint and both cannot hold | blocking |
| A blocking Open Question is still open | blocking |
| Vague behavior, an undecided boundary, a missing non-functional detail | advisory |
| Inconsistent terminology without a behavioral conflict | advisory |
| A slice that is too large or too small but still executable | advisory |

When the table does not cover a finding, choose the lower severity and say why in the report.

## Report rules

- Every finding needs a location and quoted evidence.
- No score and no percentage. List specific findings.
- The coverage matrix comes from the coverage reviewer. Do not invent rows.
- List the reviewers, the independence mode, the scale, and the number of validated candidates.

## Never

- Edit an artifact.
- Drop a finding without recording why.
- Mark the review passed while a confirmed blocking finding is open.
- Claim independence for a `degraded` review.
