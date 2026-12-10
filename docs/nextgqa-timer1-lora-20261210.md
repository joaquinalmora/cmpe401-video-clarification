# Fine-tuning Time-R1 on NExT-GQA grounding labels

Written December 10, 2026, before any training. The owner asked for a fine-tuning attempt inside a 5-hour build window (until 22:00 Eastern), with results counted only if the test is scored before the paper cutoff (December 12, 10:00 Pacific). Every Time-R1 result so far uses the released model without NExT-GQA grounding labels. This study asks whether a small LoRA fine-tune on those labels improves evidence localization on unseen test questions.

## Training data

The 3,033 questions from 519 NExT-GQA validation videos that trained the November 21 grounding heads (`outputs/grounding-20261121/train`, disjoint from the 38 development videos). Each example is the frozen prompt P1 with its question and lettered choices, and the target reply `{"answer": "<letter>", "start": <s>, "end": <e>}` with the correct answer and the question's longest labeled evidence span, clipped to the decoded video length and rounded to 0.1 s. Frames as in every Time-R1 run: 2 per second, thinned to at most 128, 224×168 pixels, with the corrected time step. Examples are ordered by a fixed hash of `cmpe401-lora-v1`, video id and question id. Training uses the first N examples in that order, with N = floor(9 hours / mean seconds per example) measured in a smoke test of 20 examples that includes the longest training video, or all 3,033 if they fit. N is fixed from step time alone before the real run, and the linear decay runs to N.

## Model and training

Time-R1-7B at revision `9cdff40f`, float16 base weights, vision encoder frozen. LoRA (rank 16, alpha 32, dropout 0.05) on the language model's attention and MLP projections, adapters in float32. One pass, batch 1 with gradient accumulation 8, AdamW at 1e-4 with 20 warm-up steps and linear decay, mixed precision with loss scaling, gradient checkpointing, and float32 cross-entropy computed only over the reply tokens (logits are not built for the prompt), seed 401. The adapter is saved every 50 optimizer steps and the run stops and saves at 10.5 hours. The loss, loss scale and skipped steps are logged; if more than 5% of optimizer steps are skipped or the loss stays non-finite, the run is reported as failed. At test the adapter is applied unmerged. Two Kaggle T4 GPUs. No setting is changed after training starts, and no development or test score is looked at during training.

## Test

A fourth NExT-GQA test cohort: the first eligible question of each of the first 200 eligible test videos in file order that are in none of the three earlier test cohorts, built with `evidence_qa/grounding/dataset.py --mode first --count 200`, those three manifests in `--exclude`, and those three plus the training manifest (`outputs/grounding-20261121/train/manifest.json`) and the development manifest in `--disjoint-from`. One kernel runs the base and fine-tuned Time-R1 on the same frames and prompt, decoding greedily as before.

- **Primary:** fine-tuned minus base mean IoU, paired bootstrap 95% interval over questions (10,000 resamples, seed 401). A change is claimed only if the interval excludes zero, in either direction.
A missing or unparseable reply counts as IoU 0. The base model tends to reply with fenced multi-line JSON and the target is one line, so part of any change may come from the output format; the missing count is reported for both.
- **Secondary, descriptive:** IoU ≥ 0.5, answer accuracy and grounded accuracy for both, N and the number of training videos it covers, and the training loss curve.

## Limits stated in advance

One configuration, one seed and one pass, with no tuning. The fine-tuned model has seen NExT-GQA's annotation style, so it is no longer "without NExT-GQA grounding labels". If training, the test or its scoring is not finished by the cutoff, the attempt is reported as incomplete and the paper does not cite a result.

## Amendment before training (December 10)

The Kaggle smoke test (20 examples, receipt kept with this study's outputs) trained cleanly at 13 s per example, with the loss falling from about 1.1 to 0.4 and no skipped optimizer step, but 3 of 20 examples ran out of memory on the first 16 GB T4. Before any real training, the owner approved one rented A100 80 GB GPU instead of the two T4s. Nothing else changes: the same model, data, order, LoRA settings, optimizer, float16 mixed precision and stopping rules. With the larger GPU a full pass of all 3,033 examples is expected to fit, so N is all 3,033 unless the measured step time on the A100 says otherwise under the rule above. The test kernel runs on the same machine.
