"""Build a private Kaggle script kernel for one NExT-GQA cohort: embeds its label-free questions, its manifest and the
unchanged clip extractor. Answer keys are never read."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--username", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--cohort", type=Path, required=True, help="directory with questions.json and manifest.json")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--kernel-args", default="", help="arguments the kernel runs with on Kaggle")
    args = ap.parse_args()
    questions = json.loads((args.cohort / "questions.json").read_text())
    manifest = [dict(video_id=row["video_id"], path=row["path"]) for row in json.loads((args.cohort / "manifest.json").read_text())]
    if {row["video_id"] for row in manifest} != set(questions):
        raise SystemExit("Manifest and questions cover different videos")
    template = (HERE / "kernel_template.py").read_text()
    for name, value in [("EXTRACT_SOURCE", (HERE.parent / "public" / "extract_media.py").read_text()),
                        ("QUESTIONS", questions), ("MANIFEST", manifest), ("DEFAULT_ARGS", args.kernel_args.split())]:
        line = f"{name} = None"
        if template.count(line) != 1:
            raise SystemExit(f"Template must contain one {line!r} line")
        template = template.replace(line, f"{name} = {value!r}", 1)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "kernel.py").write_text(template)
    meta = dict(id=f"{args.username}/cmpe401-{args.slug}", title=f"cmpe401-{args.slug}", code_file="kernel.py",
                language="python", kernel_type="script", is_private=True, enable_gpu=True, enable_internet=True,
                dataset_sources=[], competition_sources=[], kernel_sources=[])
    (args.out / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(args.out / "kernel.py")


if __name__ == "__main__":
    main()
