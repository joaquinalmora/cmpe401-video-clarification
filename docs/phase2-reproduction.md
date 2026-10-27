# Phase2 reproduction and review

The [portable weight-free recipe record](../reports/phase2-recipes-20261015.json) retains frozen model/method hashes, sampling configurations, exclusions, resource ceilings and metric scope. The [main README](../README.md) records public asset setup and local prediction; the [core reproduction guide](reproduction.md) retains adaptation/policy restoration recipes. Original sources/licenses remain in THIRD_PARTY.md and provenance.

## Cached-only candidate reports

With preserved local outputs present, run from this repository:

```sh
python3.12 -m venv .venv-reporting
.venv-reporting/bin/python -m pip install -r requirements-reporting.lock.txt
.venv-reporting/bin/python -B scripts/report_clip_fallback.py --output outputs/clip-fallback-20261015
.venv-reporting/bin/python -B scripts/report_clip_fallback.py --output outputs/clip-fallback-replication-20261015
```

The separate [reporting dependency lock](../requirements-reporting.lock.txt) includes NumPy, Matplotlib and the Requests dependency imported by the provenance helper. It avoids a sibling-repository environment and leaves the historical model lock unchanged. A fresh isolated installation from the public pinned packages passed on October 17: [install/import receipt](../reports/fresh-reporting-install-20261017.json). This verifies the report-only environment, not the full model environment or retraining. These commands require the preserved ignored caches and are not source-only demonstrations.

These load saved features/projection/case receipts and recompute the deterministic selector, pairedcounts, timingratios and uncertainty without models or media downloads. The pilot uses seed417/bootstrap418; replication uses420/421 and excludes all128pilot sources. The separate replicationrunner's six executionfunctions match the archivedpilotAST, and sharedselection/inference/interaction hashes match. Both128-casecollections completed. The positivepilot and negative replication remain separate; stop the variant, retain original candidates. Do not rerun science to improve the result.

Generated summaryfiles may be overwritten byreporting; standalone independent-review files and READMEinterpretation remain separate. Astra independently reconstructed both experimentselectors fromcaches, source identities and metadata; actual numeric results/limits are in their reportdirectories. Rawtop-three localizerdiagnostics differ from retainedofferedchoicecoverage: [metric clarification](../reports/metric-definition-clarification-20261015.md).

## Paper build and presentation

The editable paper is `docs/paper/selective-clarification-20261017.tex`; final reviewcopy is `output/pdf/selective-clarification-review-20261017.pdf`, five pages, double column including references. This dated review artifact predates October 19–20 work; current reconciliation tasks are in the [submission checklist](submission-checklist.md). Build from projectroot using installedLaTeX:

```sh
mkdir -p tmp/pdfs
pdflatex -interaction=nonstopmode -halt-on-error -output-directory tmp/pdfs docs/paper/selective-clarification-20261017.tex
pdflatex -interaction=nonstopmode -halt-on-error -output-directory tmp/pdfs docs/paper/selective-clarification-20261017.tex
```

Inspect the newPDFbefore replacing the reviewcopy. [Build/visual/research verification](../reports/paper-review-20261017.json) binds its source/PDFhash and verifies allsections, resolvedcitations, fivevisuallycheckedpages and nooverflowwarnings. Standardarticlelayout is used because the savedrequirements specify4–6pages/doublecolumn without an exacttemplate. [Three-minute narration/storyboard](presentation-script.md) is prepared; actual recording andspeaking time are not claimed.

## Reproduction limits and preserved closures

Fresh installation requires public source/media/model downloads and pinnedPython 3.12/macOSARM64dependencies; full fresh-install training is unverified. Existing frozenartifacts contain historicalabsolutepaths and researchwindowcutoffs. A later independent instance requires new output identity/deadline/source freeze and must not overwrite this evidence or silently raise its budget. Models/media/raw humanresponses staylocalandignored; localoutputslinks are not publishedassets.

Do not open old100-caseoutcomes to retune, recreate the preparedhumanreview, answer for a participant, alter browserstorage or treat syntheticQA asactualresponse. Originalfirst-policy/followup coefficients andclosures remain intact. Actualhumanbenefit would require realresponses underaseparateprotocol; it is not needed for the currentmodel/simulator paperclaim. Publication,final authorship,recording andsubmission remainhuman actions.

## October 16 relocation check

Selected source files were copied into an independent local staging directory. [Verification receipt](../reports/reproduction-relocation-20261016.json) records the checked commands and limits. This used already installed dependencies; it was not a fresh package installation, a complete publication bundle or repeated model training. Existing uncommitted/untracked source files must be included during human repository preparation; a clone of the current committed history alone does not contain all of this work.

The relocated CLI and cached-report CLI loaded successfully. The [reporting dependency check](../reports/reporting-dependencies-20261016.json) verified every pin and active transitive dependency against the actual reporting runtime, imported plotting and the relocated reporter, and forbade model-library imports. It did not reinstall dependencies or repeat candidate analysis.

The October 17 draft narrows one unverified related-work detail. The original October 15 source, PDF and receipt remain byte-identical at their historical paths; the newly dated source/PDF/receipt identify the corrected October 17 review draft, not a paper automatically incorporating later studies.

## Shared support and source export

The core project path and historical phase-two layout are distinguished in [the shared reproduction contract](../../SHARED-REPRODUCTION.md). Phase-two launchers require the parent orchestration source and some sibling time-series helpers/environment; the publication candidate includes those common sources. Old ledgers/claims/caches remain excluded, and old launch commands are not generic future-run instructions.

## October 23 current review paper

The newly reconciled [six-page paper](../output/pdf/selective-clarification-review-20261023.pdf) has [source](paper/selective-clarification-20261023.tex) and [visual/build receipt](../reports/paper-review-20261023.json). The October 17 instructions above reproduce that historical version only. To build the current source, use a fresh output directory and run `pdflatex -interaction=nonstopmode -halt-on-error -output-directory NEW_DIRECTORY docs/paper/selective-clarification-20261023.tex` twice. Check page count, resolved citations, box warnings and all rendered pages. No model processing is involved. The [updated narration](presentation-script.md) has 306 words; actual three-minute delivery/recording remain unverified.

## Historical scoped revision (before successful Terminal execution)

The [revised October 23 paper](../output/pdf/selective-clarification-review-20261023-scoped.pdf), [source](paper/selective-clarification-20261023-scoped.tex) and [build/visual receipt](../reports/paper-review-scoped-20261023.json) update the engineering status: scoped supervision passed and the real attempt refused at media DNS readiness before activation. The earlier PDFs/sources above remain dated history. Scientific findings are unchanged. The [execution amendment](intent-audit-scoped-execution-20261023.md) binds current supervisor/runtime/QA; a new network-capable preparation and activation was required at that checkpoint. Do not reset or reuse the preserved readiness refusal.

## Completed October 23 intent study and current paper

The [current six-page paper](../output/pdf/selective-clarification-review-20261023-intent.pdf), [source](paper/selective-clarification-20261023-intent.tex) and [visual/build receipt](../reports/paper-review-intent-20261023.json) include the completed audit and negative matched-learning result. Build this source twice with the same LaTeX flags above in a fresh directory, then inspect all pages. It uses standard 10-point double-column article layout; no exact course template was supplied. The [329-word narration](presentation-script.md) is a draft, not a recorded presentation. Earlier sources/PDFs remain historical artifacts.

The audit used the pinned model environment plus the accepted Python 3.12.15 / psutil 7.2.2 supervisor from the sibling time-series environment, numerical threads 2, and the [shared reproduction contract](../../SHARED-REPRODUCTION.md). Normal Terminal supplied public-media network access; the agent worker's earlier DNS refusal did not consume an activation. Learning subsequently used only verified local caches and denied worker network access. The [audit](../reports/intent-audit-20261023/summary.md), [learning summary](../reports/intent-learning-20261023/summary.md) and [prospective protocol](intent-learning-execution-20261023.md) record exact recipe, immutable budgets and limits. Activations are consumed. Do not replay historical real commands or fit again in this evidence checkout.

With ignored local audit/learning outputs retained, the following cached verification uses Python's standard library and performs no model calls, fitting or media access. Run from the video project root:

```sh
python3 -B - <<'PYTHON'
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path('src').resolve()))
from clarify_video.intent_analysis import verify_result
run = Path('outputs/intent-learning-main-20261023')
manifest = json.loads((run / 'manifest.json').read_text())
print(json.dumps(verify_result(manifest['episodes'], manifest['cheap_controls'],
                               run / 'experiment', manifest['epochs'], manifest['seeds']), indent=2))
PYTHON
```

This recomputes selected-window metrics, checkpoint selection, controls and the gate from cached JSON. It does not reconstruct tensor training or replace SHA verification of source, inputs and selected checkpoints. [Main verification](../reports/intent-learning-20261023/verification.json) and [independent review](../reports/intent-learning-20261023/independent-review.json) document those checks, full epoch/order reconstruction, conditional bootstrap and resource closure. The source export omits raw caches, models, epoch artifacts and operational ledgers; these commands require the preserved local evidence. Source-only process fixtures are available in `tests/e2e_intent_learning.py`; the real study must not be retuned to improve this negative result.

## Completed TRAIN-only diagnosis and isolated-source checks

The [fixed TRAIN-only diagnosis](../reports/intent-diagnostic-20261023/summary.md) used four unchanged training sources, one seed and 3,200 updates. Feedback resolved 1/4 pairs versus 0/4 anchor; this is partial training capacity, not held-out improvement. Its consumed activation and frozen protocol are preserved. Cached verification, with local ignored TRAIN inputs retained, uses the standard-library API below. The public fixture `verify` CLI expects fixture inputs beside its result, whereas the retained real stage keeps inputs one level above `experiment`.

```sh
python3 -B - <<'PYTHON'
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path('src').resolve()))
from clarify_video.intent_diagnostic_analysis import verify_diagnostic
run = Path('outputs/intent-diagnostic-main-20261023')
inputs = json.loads((run / 'method-inputs.json').read_text())
labels = json.loads((run / 'training-supervision.json').read_text())
print(json.dumps(verify_diagnostic(inputs, labels, run / 'experiment', 200, 641), indent=2))
PYTHON
```

No model/gradient recreation is claimed. [Independent review](../reports/intent-diagnostic-20261023/independent-review.json) corroborates metrics/order/artifact bindings and execution receipts. The [current six-page diagnostic revision](../output/pdf/selective-clarification-review-20261023-diagnostic.pdf) preserves all older sources/PDFs.

[Isolated-source verification](../reports/isolated-source-20261023/summary.md) adds all 62 copied-source regressions, 17 preflight cases, standard-library controls, a built wheel installed offline in a clean environment, installed console CLI and import-origin proof. All 340 selected source snapshot files remained unchanged. External reporting dependencies could not freshly install because the agent runtime fails public-PyPI DNS. Numerical checks explicitly reused existing dependencies. This improves source packaging evidence; it does not establish a full fresh model installation or retraining.

## Fresh main dependency installation completed

The [actual normal-Terminal installation and acceptance receipt](../reports/fresh-main-environments-20261023/summary.md) supersedes the pending main-installation status above. All 28 video main pins installed in a new Python 3.12.15 environment; consistency, fresh import origins, copied CLI, 62 regressions and 17 preflight cases passed. The other projects' main locks also passed. Report-only and optional MiniRocket environments are separate, and no full retraining/public asset bootstrap was performed. Existing scientific activations remain consumed; this setup verification authorizes no new scoring.
