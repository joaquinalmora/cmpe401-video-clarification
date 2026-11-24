"""Process E2E for the video-language-model kernel, written before it. Uses the kernel's stand-in model, so no
weights load. Failures to catch: the build not embedding the cohort and extractor unchanged, a public or
GPU-less kernel, a Flash source skipped instead of converted, an unparseable or out-of-range reply scored
instead of recorded as missing, a configuration or question absent from the predictions, answer keys reaching
the kernel, and an overwritten output."""

import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "public"))
from verify_curves import clip  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out
    out.mkdir(parents=True, exist_ok=False)
    cohort, clips = out / "cohort", out / "clips"
    clips.mkdir()
    questions = {}
    for vid, fmt in [("1001", "mp4"), ("1002", "flv")]:
        clip(clips / f"{vid}.mp4", fmt)
        questions[vid] = [dict(qid="0", question="What color is the signal light?",
                               choices=["blue", "red", "green", "white", "black"]),
                          dict(qid="1", question="What happens next?", choices=["a", "b", "c", "d", "e"])]
    cohort.mkdir()
    (cohort / "questions.json").write_text(json.dumps(questions))
    (cohort / "manifest.json").write_text(json.dumps([dict(video_id=v, path=f"x/{v}.mp4") for v in questions]))
    (cohort / "keys.json").write_text(json.dumps([dict(video_id="1001", qid="0", answer_index=1, evidence_s=[[5, 7]])]))

    built = out / "build"
    subprocess.run([sys.executable, "-B", str(HERE / "build.py"), "--username", "e2e-user", "--slug", "e2e",
                    "--cohort", str(cohort), "--out", str(built)], check=True, capture_output=True)
    meta = json.loads((built / "kernel-metadata.json").read_text())
    assert meta["is_private"] and meta["enable_gpu"] and meta["enable_internet"] and meta["id"] == "e2e-user/cmpe401-e2e"
    kernel_text = (built / "kernel.py").read_text()
    assert "evidence_s" not in kernel_text and "label_duration" not in kernel_text, "answer keys reached the kernel"
    spec = importlib.util.spec_from_file_location("kernel", built / "kernel.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.EXTRACT_SOURCE == (HERE.parent / "public" / "extract_media.py").read_text()
    assert module.DEFAULT_ARGS == []
    baked = out / "build-baked"
    subprocess.run([sys.executable, "-B", str(HERE / "build.py"), "--username", "e2e-user", "--slug", "e2e2", "--cohort",
                    str(cohort), "--out", str(baked), "--kernel-args=--models timer1_7b --configs 2:p1"], check=True)
    assert "DEFAULT_ARGS = ['--models', 'timer1_7b', '--configs', '2:p1']" in (baked / "kernel.py").read_text()
    assert module.parse_reply('{"answer": "B", "start": 5, "end": 7}', 5, 12.0) == dict(answer_index=1, span=[5.0, 7.0])
    assert module.parse_reply('Sure! ```json\n{"answer": "(C)", "start": 1.5, "end": 3}\n```', 5, 12.0)["answer_index"] == 2
    # Spans are clipped to the decoded video; nothing left after clipping, or end <= start, is missing.
    assert module.parse_reply('{"answer": "A", "start": 3, "end": 40}', 5, 12.0) == dict(answer_index=0, span=[3.0, 12.0])
    assert module.parse_reply('<think>x</think> {"answer": "A", "start": -2, "end": 4}', 5, 12.0)["span"] == [0.0, 4.0]
    for bad in ['{"answer": "F", "start": 1, "end": 2}', '{"answer": "A", "start": 4, "end": 4}',
                '{"answer": "A", "start": 13, "end": 40}', "I cannot tell.", '{"answer": "A"}', '']:
        assert module.parse_reply(bad, 5, 12.0) is None, bad

    command = [sys.executable, "-B", str(built / "kernel.py"), "--fake", "--clips", str(clips), "--out", str(out / "run"),
               "--configs", "1:p1", "2:p2"]
    proc = subprocess.run(command, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-3000:]
    receipt = json.loads((out / "run" / "receipt.json").read_text())
    assert receipt["converted"] == ["1002"] and receipt["fake"] is True
    sampled = receipt["sampled"]["1:p1"]["1001"]
    assert sampled["frames"] == 12 and sampled["fps"] == 1.0, sampled
    predictions = json.loads((out / "run" / "predictions.json").read_text())
    assert set(predictions) == {"fake|1|p1", "fake|2|p2"}, set(predictions)
    for config, cases in predictions.items():
        assert set(cases["predictions"]) | set(cases["missing"]) == {"1001-0", "1001-1", "1002-0", "1002-1"}, config
        assert cases["missing"] == ["1001-1", "1002-1"], cases["missing"]  # the stand-in replies badly to qid 1
        assert cases["predictions"]["1001-0"] == dict(answer_index=1, span=[5.0, 7.0])
        assert "1001-1" in cases["raw"] and cases["raw"]["1001-1"] == "I cannot tell."
    assert subprocess.run(command, capture_output=True).returncode != 0
    result = dict(status="passed", checks=["cohort and extractor embedded", "private GPU kernel", "no answer keys in kernel",
                  "reply parsing and range checks", "Flash source converted", "unparseable replies listed as missing",
                  "every configuration and question present", "overwrite refused"])
    (out / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
