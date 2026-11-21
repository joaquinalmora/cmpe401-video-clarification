"""Extract only the listed NExT-GQA clips from a local ZIP or a range-capable public mirror."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import zipfile

ARCHIVE = (
    "https://huggingface.co/datasets/rhymes-ai/NeXTVideo/resolve/"
    "7e8ea8e056742292b95688d92a0773e05df00393/NExTVideo.zip"
)


class PublicArchive(io.RawIOBase):
    """Seek a remote ZIP by byte ranges, refusing a response containing the whole archive."""

    def __init__(self):
        self.pos = 0
        self.cache_start, self.cache = 0, b""
        self.total = 0
        self.fetch(0, 0)

    def fetch(self, start, end):
        request = Request(
            f"{ARCHIVE}?download=true&part={start}-{end}",
            headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"},
        )
        with urlopen(request, timeout=35) as response:
            if response.status != 206:
                raise OSError("Archive mirror must support HTTP byte ranges")
            bounds, size = response.headers["Content-Range"].split("/")
            if bounds != f"bytes {start}-{end}" or (
                self.total and int(size) != self.total
            ):
                raise OSError("Inconsistent archive range or size")
            self.total = int(size)
            self.cache = response.read(end - start + 2)
            if len(self.cache) != end - start + 1:
                raise OSError("Incomplete archive range")
            self.cache_start = start

    def tell(self):
        return self.pos

    def seekable(self):
        return True

    def seek(self, offset, whence=0):
        pos = {0: 0, 1: self.pos, 2: self.total}[whence] + offset
        if pos < 0:
            raise OSError("Negative archive offset")
        self.pos = pos
        return pos

    def read(self, size=-1):
        amount = self.total - self.pos if size < 0 else min(size, self.total - self.pos)
        if amount <= 0:
            return b""
        if amount > 16 * 1024**2:
            raise OSError("Unexpectedly large archive read")
        start = self.pos - self.cache_start
        if start < 0 or start + amount > len(self.cache):
            self.fetch(
                self.pos, min(self.total - 1, self.pos + max(amount, 1024**2) - 1)
            )
            start = 0
        self.pos += amount
        return self.cache[start : start + amount]


def extract(archive, manifest, out):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp, zipfile.ZipFile(archive) as z:
        data = Path(tmp) / "clips"
        data.mkdir()
        receipts = []
        for item in manifest:
            vid = item["video_id"]
            if not vid.isdecimal():
                raise ValueError("Invalid video identifier")
            name = item["path"]
            matches = [
                p
                for p in z.namelist()
                if not p.startswith("__MACOSX/")
                and (p == name or p.endswith("/" + name))
            ]
            if len(matches) != 1:
                raise ValueError(
                    f"Expected one archive member for {name}; found {len(matches)}"
                )
            info = z.getinfo(matches[0])
            if info.file_size > 128 * 1024**2:
                raise ValueError(f"Source {name} exceeds supported media size")
            dest = data / f"{vid}.mp4"
            with z.open(info) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            with dest.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            receipts.append(
                dict(
                    video_id=vid,
                    member=info.filename,
                    bytes=info.file_size,
                    sha256=digest,
                )
            )
        (data / "sources.json").write_text(json.dumps(receipts, indent=2) + "\n")
        data.rename(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument(
        "--archive",
        type=Path,
        help="Existing local NExTVideo.zip; otherwise read only the required ranges of the public mirror",
    )
    args = ap.parse_args()
    if args.archive:
        source = args.archive.open("rb")
    else:
        source = PublicArchive()
    with source:
        extract(source, json.loads(args.manifest.read_text()), args.out)
