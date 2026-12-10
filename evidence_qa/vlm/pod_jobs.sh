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
    rm -rf train-build
    python $V/lora_build.py --username none --slug lora --out train-build
    python train-build/kernel.py --out "$W/train" ;;
  test)
    R=repo/reports/nextgqa-timer1-lora-20261210
    [ -d clips4 ] || python repo/evidence_qa/public/extract_media.py "$R/test-cohort-manifest.json" clips4
    python $V/lora_eval.py --questions "$R/test-questions.json" --clips clips4 --adapter "$W/train/adapter" --out "$W/test" ;;
  fullres)
    WORK="$W/fullres" OUT="$W/fullres/out" bash $V/fullres_run.sh ;;
esac
touch "$W/$JOB.done"
