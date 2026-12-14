# Historical report plan

The [December paper, slides and supporting results](submission-checklist.md) supersede this planning document. The timeline below records the earlier requirements and drafts.

## Recorded course requirements

Source: the existing Tolaria course note `Courses/CMPE 401/CMPE 401.md`, read September 22. It records the September 14 project brief and clarification, plus Lecture 1 PDF page 16. These are saved course requirements, not a fresh Canvas check.

- **Report:** 4–6 pages, double column; Introduction, Related Work, Methods, Results, Conclusion, and References required. Include the abstract requested for this project and a discussion of limitations.
- **Repository:** documented source, experimental results, and trained models or reproduction instructions. README should communicate objective, use, and key findings.
- **Presentation:** three minutes explaining problem, approach, results, and takeaways.
- **Recorded deadline:** December 13. Later course changes are unverified.
- **Rubric:** report 20 points, video 15, repository 5. Clarity, model design, reflection, and technical understanding matter; reproduction is allowed. No mandatory architecture-novelty, GPU, or accuracy threshold is stated in the saved rubric.
- **Still unspecified:** exact template/citation style, whether references and cover count toward the page limit, applicable cover/contribution details (solo participation is confirmed). Do not put student IDs in the repository.

## Working writing structure

The broader implementation, human evaluation, and submission sequence is in [the roadmap](roadmap.md).

The canonical working draft is [academic-report.md](academic-report.md); detailed evidence stays in `reports/` and the historical [research log](research-log.md). The [October 17 five-page review PDF](../output/pdf/selective-clarification-review-20261017.pdf), [editable source](paper/selective-clarification-20261017.tex) and [verification](../reports/paper-review-20261017.json) are dated artifacts. They predate October 19–20 extensions. Use [the submission checklist](submission-checklist.md) for current coverage and remaining formatting/review actions; preserve the old verified files when producing an updated version.

Keep the final paper within the recorded page range: concise motivation/related work, enough method detail to distinguish prediction inputs from supervision, one main comparison table, uncertainty/cost/error analysis and the limitations that change interpretation. The working report is an extended evidence draft; its current abstract/conclusion incorporate later extensions, with the current formatted revision linked from the checklist. Current coverage/status belongs in the checklist, not a second section-by-section progress table here.

## Result and checkpoint discipline

Record fixed settings before an experiment. After each meaningful checkpoint, save outcomes, errors, hashes, commands, source exclusions, and limits. Keep first attempts and failures, including a simpler baseline winning. Link prose claims to their run artifacts. Distinguish new training, upstream pretraining, development selection, ideal-answer simulation, and actual human responses.

For the final submission, the key table should compare direct answer, always ask, fixed and tuned gap rules, and the learned policy on a frozen evaluation. Show retrieval success alongside question count and unresolved human outcomes. A compact pipeline diagram can show that references create targets but never enter policy inference. Earlier hand-designed exercises belong in protocol-development context or supplementary notes, not as evidence of learned-model improvement.

The user confirmed solo participation and professor approval of the scope and trained component. A [three-minute narration/storyboard](presentation-script.md) is prepared (355 words; actual delivery time unmeasured). Recording and remote GitHub publication remain human actions. Human review is optional for the model-focused localization/simulation claim; it is needed for actual human-benefit claims. This plan does not publish anything or start another human-review round.
