"""Keep weights local while retaining exact follow-up freeze recovery metadata."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.data import ROOT
from clarify_video.freeze_archive import archive, restore

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['archive', 'restore'])
    args = parser.parse_args()
    result = archive(ROOT) if args.action == 'archive' else restore(ROOT)
    print(json.dumps({key: result[key] for key in ['frozen_sha256', 'policy_sha256']}, indent=2))
