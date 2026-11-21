"""A different source video or shuffled answers must never enter the public cohort score."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    cohort = root / "cohort"
    (cohort / "requests").mkdir(parents=True)
    predictions = root / "runs" / "123-1"
    predictions.mkdir(parents=True)
    request = {"question": "Which one?", "choices": ["a", "b", "c", "d", "e"]}
    key = {"id": "123-1", "answer_index": 1, "evidence_s": [[2, 4]], "duration_s": 6}
    import hashlib

    payload = json.dumps(request).encode()
    digest = hashlib.sha256(payload).hexdigest()
    (cohort / "requests/123-1.json").write_bytes(payload)
    (cohort / "keys.json").write_text(json.dumps([key]))
    (cohort / "manifest.json").write_text(
        json.dumps([{"id": "123-1", "video_id": "123", "request_sha256": digest}])
    )
    (root / "sources.json").write_text(
        json.dumps([{"video_id": "123", "sha256": "a" * 64}])
    )
    prediction = dict(
        **request,
        input_sha256="b" * 64,
        method="clip",
        duration_s=6,
        search_s=[0, 6],
        coarse=dict(answer_index=1, evidence_s=[2, 4]),
        refined=dict(answer_index=1, evidence_s=[2, 4]),
    )

    def run():
        (predictions / "prediction.json").write_text(json.dumps(prediction))
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / "score.py"),
                str(cohort / "keys.json"),
                str(root / "runs"),
                "--sources",
                str(root / "sources.json"),
            ],
            capture_output=True,
        )

    assert run().returncode != 0
    prediction["input_sha256"] = "a" * 64
    result = run()
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["refined"]["joint"] == 1
    prediction["choices"] = list(reversed(prediction["choices"]))
    assert run().returncode != 0
    print("Matching media accepted; substituted media and shuffled answers rejected.")
