# Time-R1 with larger frames on a rented GPU

Written December 10, 2026, before the run. All Time-R1 results in the paper use frames reduced to fit two free 16 GB T4 GPUs: 224×168 pixels and at most 128 frames per video. This study asks how much that reduction costs, by rerunning Time-R1 on the third test cohort with larger frames on one rented GPU. The owner approved up to $20 of rented compute on December 10. It is a sensitivity analysis, not a new test claim: the third cohort's answers were scored once already, and nothing here is chosen from its results.

## Change

Only two settings change from the frozen kernel (`evidence_qa/vlm/kernel_template.py`, configuration 2 frames per second with prompt P1, model revision `9cdff40f`, float16, greedy decoding): frame size 448×336 instead of 224×168, and at most 256 frames instead of 128. Both are set by overriding the template's `FRAME_SIZE` and `MAX_FRAMES` constants at run time (`evidence_qa/vlm/fullres_run.sh`); the template file itself is unchanged. The run uses one 80 GB A100, so the GPU type also differs; the receipt records it, and torch and transformers versions are reported against November's.

## Comparison

The same 200 questions, clips and scorer as the third cohort. Reported side by side with that cohort's reduced-frame run: mean IoU, IoU ≥ 0.5, answer and grounded accuracy, and the paired mean IoU difference (larger minus reduced frames) with a bootstrap 95% interval over questions (10,000 resamples, seed 401). This is descriptive: it says how sensitive the result is to frame size, and the paper's claims stay on the reduced-frame runs.

## Run

One run, on a machine the owner rents. A run that does not finish within 3 hours, or would exceed the $20 limit, is stopped and reported as incomplete.
