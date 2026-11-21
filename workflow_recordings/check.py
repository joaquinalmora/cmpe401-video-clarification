"""Check the public comparator CLI on a separate set of rendered recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CASES = {'pace': None, 'save-failure': 5, 'same-failure': None, 'wrong-detail': 4, 'browser-pace': None}


def run(videos, output):
    cli = HERE.parent / 'workflow_compare/compare.py'
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for name, expected in CASES.items():
        source = videos / name
        result_dir = output / name
        subprocess.run([sys.executable, '-B', str(cli), str(source / 'reference.mp4'),
                        str(source / 'candidate.mp4'), '--out', str(result_dir)], check=True)
        result = json.loads((result_dir / 'result.json').read_text())
        event = result['events'][0]['candidate_s'] if result['events'] else None
        def passed(status, onset):
            if expected is None:
                return status == 'no_change'
            return status == 'difference' and onset is not None and abs(onset - expected) <= 1
        baseline = result['baseline']
        base_time = baseline.get('time_s')
        rows.append(dict(case=name, expected_candidate_s=expected, status=result['status'], candidate_s=event,
                         passed=passed(result['status'], event), baseline=baseline,
                         baseline_passed=passed(baseline['status'], base_time)))
    receipt = dict(method_sha256=hashlib.sha256(cli.read_bytes()).hexdigest(),
                   protocol_sha256=hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest(),
                   cases=rows, passed=sum(r['passed'] for r in rows), denominator=len(rows))
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    run(args.videos.resolve(), args.output.resolve())
