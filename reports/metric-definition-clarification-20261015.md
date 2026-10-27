# Metric and execution definitions clarified

Astra's paper review found terminology that could conflate distinct experiments. No predictions, labels, trained weights, thresholds or historical receipts changed.

- Baseline/localizer-comparison top-three diagnostics use the first three raw ranked predictions before suppression (`metrics.evaluate`, `row['candidates'][:3]`). The reported19/30and19→21/30are raw-rankedtop-three results.
- Policy and new CLIPcandidate studies evaluate the retained offered-choice set after the documented NMS. Their coverage values are not interchangeable with rawtop-three diagnostics.
- Policylabel0 includes both first-correct and unrepairable cases. Only the unrepairable category means no offered interval reaches the annotated IoU threshold; that does not prove the event is absent from the video.
- The nested399-source diagnostic uses converged L-BFGS-B logistic fits and exact inner-out-of-fold threshold search. The historical first policy uses1000fixed gradient-descentsteps and a fixed thresholdgrid. These are separate recipes.
- Initial baseline/policy collection used four PyTorchthreads. The frozen30-source localizer comparison and new candidate studies used two predictionthreads; a constructor briefly setting four does not define measured inference threads.

The five-page paper and living academic draft now state these distinctions. [Paper review receipt](paper-review-20261015.json) · [Raw diagnostic implementation](../src/clarify_video/metrics.py) · [Policylabel definition](../src/clarify_video/policy.py) · [Nested protocol](../docs/policy-nested-plan.md).
