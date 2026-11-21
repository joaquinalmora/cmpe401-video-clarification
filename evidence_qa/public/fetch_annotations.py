"""Download or verify the pinned public annotation inputs used in the two examples."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent


def check(payload, record):
    digest = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
    if digest != record["git_blob"] or len(payload) != record["bytes"]:
        raise ValueError(
            "Source bytes differ from pinned Git object: " + record["name"]
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--verify", action="store_true", help="Verify existing files offline"
    )
    args = parser.parse_args()
    sources = json.loads((HERE / "sources.json").read_text())
    args.directory.mkdir(parents=True, exist_ok=True)
    for source in sources:
        path = args.directory / source["name"]
        if args.verify or path.exists():
            check(path.read_bytes(), source)
        else:
            with urlopen(source["url"], timeout=30) as response:
                data = response.read(source["bytes"] + 1)
            check(data, source)
            with path.open("xb") as stream:
                stream.write(data)
    print(f"{len(sources)} public source files match their upstream Git objects.")
