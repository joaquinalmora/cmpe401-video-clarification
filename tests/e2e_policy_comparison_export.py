"""Process E2E for the offline policy-comparison view exporter, written before the exporter.

Builds a one-source synthetic harness run, then exports. Ways the exporter could fail:
- a policy's pool differs from the study path's coordinator-built pool, or a policy shows
  windows other than its locked per-source plan record;
- it opens the cohort directory (scorer input) or embeds any target-derived field;
- it accepts an unfinished workspace, a source whose media failed, or an existing output;
- the embedded video is not the bound prefix, or repeated exports differ.
Run with the model environment's interpreter (ffmpeg, psutil, ftfy, regex).
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]
from clarify_video import nlq_study  # noqa: E402
from e2e_nlq_study import fixture, order  # noqa: E402

EXPORT = ROOT / 'scripts/export_policy_comparison.py'


def run(output, tokenizer):
    assert output.is_relative_to(ROOT / 'outputs')
    output.mkdir(parents=True, exist_ok=False)
    checks = []

    def invoke(name, *args, success=True):
        proc = subprocess.run([sys.executable, '-B', *map(str, args)], capture_output=True, text=True, timeout=1200,
                              env=os.environ | {'PYTHONDONTWRITEBYTECODE': '1'})
        (output / (name + '.log')).write_text(proc.stdout + proc.stderr)
        assert (proc.returncode == 0) == success, name + '\n' + proc.stdout[-2000:] + proc.stderr[-2000:]
        return proc

    def load(path):
        return json.loads(Path(path).read_text())

    excluded = sorted(['synthetic-video-%03d' % i for i in range(130)], key=lambda v: order('source', v))[3:8]
    release, _, _ = fixture(130, excluded)
    (output / 'nlq_val.json').write_text(json.dumps(release))
    (output / 'exclusions.json').write_text(json.dumps(excluded))
    invoke('prepare-study', ROOT / 'scripts/nlq_study.py', 'prepare', '--annotations', output / 'nlq_val.json',
           '--release', 'v2-synthetic', '--exclusions', output / 'exclusions.json', '--tokenizer-dir', tokenizer,
           '--output', output / 'prepared')
    rows = load(output / 'prepared/method-manifest.json')['rows']
    clips = output / 'clips'
    clips.mkdir()
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'testsrc2=s=1280x720:r=2:d=305', '-an',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                    str(clips / (rows[0]['clip_uid'] + '.mp4'))], check=True, timeout=300)
    harness = ROOT / 'scripts/run_nlq_harness.py'
    for name, scout in [('workspace', '2'), ('unfinished', '1')]:
        invoke('harness-prepare-' + name, harness, 'prepare', '--prepared', output / 'prepared', '--clips', clips,
               '--mode', 'synthetic', '--scout', scout, '--gross-seconds', '900', '--output', output / name)
    invoke('harness-run', harness, 'run', '--workspace', output / 'workspace')
    workspace = output / 'workspace'

    os.chmod(output / 'prepared', 0)  # the exporter must never need the cohort directory or its scorer input
    try:
        invoke('export', EXPORT, '--workspace', workspace, '--source-number', '0', '--output', output / 'view')
        invoke('export-again', EXPORT, '--workspace', workspace, '--source-number', '0', '--output', output / 'view-again')
    finally:
        os.chmod(output / 'prepared', 0o755)
    html = (output / 'view/index.html').read_text()
    assert html == (output / 'view-again/index.html').read_text(), 'exports must be deterministic'
    payload = json.loads(re.search(r'<script id="run-data" type="application/json">(.*?)</script>', html, re.S).group(1))
    record = load(workspace / 'sources/000/plan-record.json')
    source = load(workspace / 'sources.json')[0]
    windows = {int(k): v for k, v in source['windows'].items()}
    assert payload['evidenceMode'] == 'synthetic_fixture' and payload['query'] == rows[0]['query']
    assert [p['id'] for p in payload['policies']] == ['coarse2', 'uniform2', 'exhaustive3']
    for policy in payload['policies']:
        assert policy['windows'] == record[policy['id']], policy['id']
        method, budget = nlq_study.POLICIES[policy['id']]
        request = nlq_study._request(dict(source_id=rows[0]['source_id'], query=rows[0]['query']), 'b' * 64,
                                     source['media'], method, budget, source['coarse'] if method == 'coarse' else None)
        expected = nlq_study._pool(request, windows)
        assert policy['candidates'] == expected['candidates'], policy['id']
        assert policy['cost']['seconds'] > 0 and 'fine_calls' in policy['cost']
    assert payload['relevance'] == source['coarse']['relevance']
    prefix = load(workspace / 'sources/000/prefix/result.json')
    assert hashlib.sha256(base64.b64decode(payload['videoBase64'])).hexdigest() == prefix['sha256'] == payload['videoSha256']
    lowered = html.lower()
    assert 'scorer' not in lowered and '"target' not in lowered and 'clip_start_sec' not in lowered
    assert 'quality unmeasured' in lowered
    receipt = load(output / 'view/receipt.json')
    assert receipt['new_model_calls'] == 0 and receipt['html_sha256'] == hashlib.sha256((output / 'view/index.html').read_bytes()).hexdigest()
    checks.append('pools equal the study path\'s coordinator pools per locked plan record; deterministic; cohort directory never opened')

    invoke('deny-unfinished', EXPORT, '--workspace', output / 'unfinished', '--source-number', '0', '--output', output / 'x1', success=False)
    invoke('deny-failed-source', EXPORT, '--workspace', workspace, '--source-number', '1', '--output', output / 'x2', success=False)
    invoke('deny-overwrite', EXPORT, '--workspace', workspace, '--source-number', '0', '--output', output / 'view', success=False)
    checks.append('refuses an unfinished workspace, a source without acquired media and overwriting')

    (output / 'browser-fixture.json').write_text(json.dumps(dict(
        query=payload['query'], policies={p['id']: dict(windows=p['windows'], candidates=len(p['candidates'])) for p in payload['policies']},
        evidenceMode=payload['evidenceMode'])))
    receipt = dict(status='passed', checks=checks, synthetic_stage_backends=True, real_model_calls=0,
                   command=[sys.executable, '-B', str(Path(__file__).resolve()), '--output', str(output),
                            '--tokenizer-dir', str(tokenizer)])
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tokenizer-dir', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.tokenizer_dir.resolve()), indent=2))
