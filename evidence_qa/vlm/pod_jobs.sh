#!/usr/bin/env bash
# Rented-GPU jobs for December 10 (docs/nextgqa-timer1-lora-20261210.md, docs/nextgqa-timer1-fullres-20261210.md).
# Usage: pod_jobs.sh train | test | fullres. Each writes under /workspace/jobs/<job> and a .done marker.
set -euo pipefail
JOB=$1
W=/workspace/jobs
mkdir -p "$W"
cd "$W"
[ -d repo ] || git clone --depth 1 https://github.com/joaquinalmora/cmpe401-video-clarification.git repo
git -C repo pull --ff-only -q
pip install --quiet "transformers==5.20.2" peft accelerate huggingface_hub numpy
pip uninstall -y -q torchao 2>/dev/null || true
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
V=repo/evidence_qa/vlm
case "$JOB" in
  train)
    # Rebuild the training set from the pinned public NExT-GQA files (identical to outputs/grounding-20261121/train).
    B=https://raw.githubusercontent.com/doc-doc/NExT-GQA/63772e0256ad9e34b83d6a108f1ba2041b924607/datasets/nextgqa
    mkdir -p ann
    for f in val.csv gsub_val.json map_vid_vidorID.json; do [ -f "ann/$f" ] || curl -sfL -o "ann/$f" "$B/$f"; done
    rm -rf train-set train-build
    python repo/evidence_qa/grounding/dataset.py ann/val.csv ann/gsub_val.json train-set --mode all \
      --videos repo/reports/nextgqa-timer1-lora-20261210/train-manifest.json
    python $V/lora_build.py --username none --slug lora --out train-build --train train-set --video-map ann/map_vid_vidorID.json
    # Fetch clips first, retrying network failures; the extractor only publishes a complete folder.
    for attempt in 1 2 3 4 5; do
      [ -d train-clips ] && break
      python repo/evidence_qa/public/extract_media.py train-build/manifest.json train-clips || sleep 60
      echo "clip fetch attempt $attempt done"
    done
    rm -rf "$W/train"
    python train-build/kernel.py --clips train-clips --out "$W/train" ;;
  test)
    R=repo/reports/nextgqa-timer1-lora-20261210
    for attempt in 1 2 3 4 5; do
      [ -d clips4 ] && break
      python repo/evidence_qa/public/extract_media.py "$R/test-cohort-manifest.json" clips4 || sleep 60
    done
    python $V/lora_eval.py --questions "$R/test-questions.json" --clips clips4 --adapter "$W/train/adapter" --out "$W/test" ;;
  fullres)
    WORK="$W/fullres" OUT="$W/fullres/out" bash $V/fullres_run.sh ;;
esac
touch "$W/$JOB.done"
