"""Verify source selection, archive completeness and failure cleanup at the CLI boundary."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    with zipfile.ZipFile(root / "small.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("NExTVideo/0101/14.mp4", b"reference-clip-bytes")
        z.writestr("misc/other.mp4", b"unselected")
    manifest = root / "manifest.json"

    def run(name):
        return subprocess.run(
            [
                sys.executable,
                "-B",
                str(HERE / "extract_media.py"),
                str(manifest),
                str(root / name),
                "--archive",
                str(root / "small.zip"),
            ],
            capture_output=True,
        )

    manifest.write_text(json.dumps([dict(video_id="14", path="0101/14.mp4")]))
    good = run("camera")
    assert good.returncode == 0, good.stderr
    assert sorted(p.name for p in (root / "camera").iterdir()) == [
        "14.mp4",
        "sources.json",
    ]
    assert (root / "camera/14.mp4").read_bytes() == b"reference-clip-bytes"
    assert run("camera").returncode != 0
    manifest.write_text(json.dumps([dict(video_id="15", path="0101/15.mp4")]))
    assert run("missing").returncode != 0 and not (root / "missing").exists()
    print("Subset, receipt, overwrite and incomplete-archive checks passed.")
