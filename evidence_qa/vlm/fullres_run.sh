#!/usr/bin/env bash
# Time-R1 with larger frames on the third NExT-GQA test cohort (docs/nextgqa-timer1-fullres-20261210.md).
# Run on a rented GPU machine with Python 3.10+ and CUDA. Writes predictions.json and receipt.json to $OUT.
set -euo pipefail
WORK=${WORK:-/workspace/fullres}
OUT=${OUT:-$WORK/out}
mkdir -p "$WORK"
cd "$WORK"
[ -d repo ] || git clone --depth 1 https://github.com/joaquinalmora/cmpe401-video-clarification.git repo
pip install --quiet "transformers==5.20.2" accelerate huggingface_hub numpy
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
R=repo/reports/nextgqa-timer1-replication-20261210
mkdir -p cohort
cp "$R/test-questions.json" cohort/questions.json
cp "$R/test-cohort-manifest.json" cohort/manifest.json
[ -d clips ] || python repo/evidence_qa/public/extract_media.py cohort/manifest.json clips
rm -rf build
python repo/evidence_qa/vlm/build.py --username none --slug fullres --cohort cohort --out build
python - "$OUT" "$@" <<'EOF'
import runpy
import sys
out = sys.argv[1]
kernel = runpy.run_path("build/kernel.py", run_name="kernel")
# The functions read these constants from their own module namespace; override them there.
kernel["main"].__globals__.update(FRAME_SIZE=(448, 336), MAX_FRAMES=256)
sys.argv = ["kernel", "--clips", "clips", "--out", out, *sys.argv[2:]] if len(sys.argv) > 2 else \
    ["kernel", "--clips", "clips", "--out", out, "--models", "timer1_7b", "--configs", "2:p1"]
kernel["main"]()
EOF
echo "Done. Download $OUT/predictions.json and $OUT/receipt.json."
