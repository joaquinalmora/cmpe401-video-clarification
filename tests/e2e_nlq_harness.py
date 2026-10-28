"""Process E2E for the M4 execution harness, written before the harness.

Synthetic stage backends over the public-schema NLQ fixture and generated media
(long, high-resolution, nonzero-start). Ways the harness could fail:
- a prefix is not exactly 9000 CFR30 frames from time 0, exceeds 1920x1080 or
  200 MB, or is not downscaled to the fixed 288 px short side (Amendment A);
- a short or missing clip is not mapped to decoded_duration_short/acquisition;
- a source's windows run before its per-source plan record exists, or the batch
  nlq plan differs from those records;
- a worker can open the scorer input or annotations;
- a failed stage aborts the run, is retried, or becomes unattempted;
- the gross cap does not leave remaining sources unattempted;
- an environment-probe failure is recorded as model failures;
- the activation can be reused; costs omit failed or shared work;
- a supervisor refusal before launch crashes the run or records a model failure;
- harness outputs cannot be planned, locked and scored by the study path.
Run with the model environment's interpreter: needs ffmpeg, psutil, ftfy and regex.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / 'scripts/run_nlq_harness.py'
STUDY = ROOT / 'scripts/nlq_study.py'
sys.path.insert(0, str(ROOT / 'tests'))
from e2e_nlq_study import fixture, order  # noqa: E402


def run(output, tokenizer):
    assert output.is_relative_to(ROOT / 'outputs')
    output.mkdir(parents=True, exist_ok=False)
    checks = []

    def invoke(name, script, *args, success=True, env=None, timeout=1800):
        proc = subprocess.run([sys.executable, '-B', str(script), *map(str, args)], capture_output=True, text=True,
                              timeout=timeout, env=(env or os.environ) | {'PYTHONDONTWRITEBYTECODE': '1'})
        (output / (name + '.log')).write_text(proc.stdout + proc.stderr)
        assert (proc.returncode == 0) == success, name + '\n' + proc.stdout[-3000:] + proc.stderr[-3000:]
        return proc

    def load(path):
        return json.loads(Path(path).read_text())

    excluded = sorted(['synthetic-video-%03d' % i for i in range(130)], key=lambda v: order('source', v))[3:8]
    release, _, _ = fixture(130, excluded)
    (output / 'nlq_val.json').write_text(json.dumps(release))
    (output / 'exclusions.json').write_text(json.dumps(excluded))
    invoke('prepare-study', STUDY, 'prepare', '--annotations', output / 'nlq_val.json', '--release', 'v2-synthetic',
           '--exclusions', output / 'exclusions.json', '--tokenizer-dir', tokenizer, '--output', output / 'prepared')
    rows = load(output / 'prepared/method-manifest.json')['rows']

    clips = output / 'clips'
    clips.mkdir()

    def clip(row, size, seconds, start=0.0):
        path = clips / (row['clip_uid'] + '.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', f'testsrc2=s={size}:r=2:d={seconds}',
                        '-output_ts_offset', str(start), '-an', '-c:v', 'libx264', '-preset', 'ultrafast',
                        '-pix_fmt', 'yuv420p', str(path)], check=True, timeout=300)
        return path

    clip(rows[0], '1920x1080', 320, start=1.5)   # high resolution, longer than 300 s, nonzero start
    clip(rows[1], '1280x720', 305)
    clip(rows[2], '640x360', 290)                # decoded_duration_short
    # rows[3:] have no clip: acquisition failures
    clip_hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in clips.iterdir()}

    def workspace(name, *extra):
        invoke('harness-prepare-' + name, HARNESS, 'prepare', '--prepared', output / 'prepared', '--clips', clips,
               '--mode', 'synthetic', '--output', output / name, *extra)
        return output / name

    scout = workspace('scout', '--scout', '3', '--gross-seconds', '900')
    invoke('scout-run', HARNESS, 'run', '--workspace', scout)
    ending = load(scout / 'ending.json')
    assert ending['status'] == 'complete' and ending['sources_attempted'] == 3 and ending['scout'] is True
    statuses = {r['source_id']: r for r in load(scout / 'sources.json')}
    first, second, short = (statuses[rows[i]['source_id']] for i in range(3))
    assert first['media']['status'] == 'acquired' and second['media']['status'] == 'acquired'
    assert short['media'] == dict(status='failed', stage='decoded_duration_short', reason=short['media']['reason'])
    prefix = load(scout / first['directory'] / 'prefix/result.json')
    assert prefix['frames'] == 9000 and prefix['first_pts'] == 0 and prefix['duration'] == 300
    assert (prefix['width'], prefix['height']) == (512, 288) and prefix['bytes'] < 200_000_000  # Amendment A
    assert prefix['preset'] == 'veryfast' and prefix['pixel_format'] == 'yuv420p' and prefix['crf'] == 18
    assert prefix['source_probe']['start_time'] == 1.5 and prefix['source_probe']['width'] == 1920
    events = [e['event'] for e in load(scout / 'events.json') if e['source_id'] == rows[0]['source_id']]
    assert events.index('plan-record') < events.index('media') < events.index('retrieve-0'), events
    assert all(load(scout / s['directory'] / f'retrieve-{w}/control.json')['status'] == 'complete'
               for s in [first, second] for w in range(3))
    assert all(clip_hashes[p.name] == hashlib.sha256(p.read_bytes()).hexdigest() for p in clips.iterdir())
    checks.append('scout: exact 288p CFR30 prefixes from long/high-res/nonzero-start clips, short clip mapped, plan record before windows')

    costs = load(scout / 'costs.json')
    assert costs['physical']['stages'] and costs['common_preparation_seconds'] > 0
    assert costs['logical']['coarse2']['coarse_seconds'] > 0 and costs['logical']['uniform2']['coarse_seconds'] == 0
    assert all(k in costs['logical']['exhaustive3'] for k in ['seconds', 'fine_calls', 'failed_seconds'])
    assert costs['scout_projection']['max_source_seconds'] > 0 and costs['scout_projection']['safety_factor'] == 1.5
    checks.append('costs: per-stage physical record, shared preparation once, logical per policy with failed work, max-based projection')

    invoke('deny-reuse', HARNESS, 'run', '--workspace', scout, success=False)
    probe = workspace('probe', '--scout', '2', '--gross-seconds', '900', '--scenario', 'probe-scorer')
    invoke('probe-run', HARNESS, 'run', '--workspace', probe)
    probed = load(probe / 'sources.json')[0]
    assert probed['coarse']['status'] == 'failed' and 'denied' in probed['coarse']['reason'].lower(), probed['coarse']
    checks.append('workers cannot open the scorer input; a started stage that fails is failed, not unattempted; activation single-use')

    env = dict(os.environ, PATH='/nonexistent')
    broken = workspace('broken', '--scout', '2', '--gross-seconds', '900')
    invoke('broken-run', HARNESS, 'run', '--workspace', broken, success=False, env=env)
    broken_ending = load(broken / 'ending.json')
    assert broken_ending['status'] == 'environment_probe_failed' and not (broken / 'sources.json').exists()
    checks.append('a failed pre-stage environment probe stops the run without recording model failures')

    drifted = workspace('drifted', '--scout', '2', '--gross-seconds', '900')
    plan = load(drifted / 'ledger/plan.json')
    (drifted / 'ledger/plan.json').write_text(json.dumps(plan | dict(research_memo_sha256='0' * 64)))
    invoke('drifted-run', HARNESS, 'run', '--workspace', drifted, success=False)
    assert load(drifted / 'ending.json')['status'] == 'pre_launch_refusal'
    assert [r['media']['status'] for r in load(drifted / 'sources.json')] == ['unattempted', 'unattempted']
    checks.append('a supervisor refusal before launch ends the run cleanly; nothing that never started is recorded as failed')

    capped = workspace('capped', '--gross-seconds', '20')
    invoke('capped-run', HARNESS, 'run', '--workspace', capped)
    capped_rows = load(capped / 'sources.json')
    assert load(capped / 'ending.json')['status'] == 'gross_cap'
    assert capped_rows[-1]['media']['status'] == 'unattempted' and len(capped_rows) == len(rows)
    checks.append('gross cap leaves remaining sources unattempted')

    full = workspace('full', '--gross-seconds', '1800')
    invoke('full-run', HARNESS, 'run', '--workspace', full)
    assert load(full / 'ending.json')['status'] == 'complete'
    invoke('study-plan', STUDY, 'plan', '--prepared', output / 'prepared', '--input', full / 'plan-input.json',
           '--output', output / 'study-plan')
    batch = load(output / 'study-plan/plan.json')
    records = {r['source_id']: r for r in load(full / 'plan-records.json')}
    for row in batch['rows']:
        if row['status'] == 'planned':
            assert {p: v.get('windows') for p, v in row['policies'].items()} == records[row['source_id']]['windows']
    invoke('study-lock', STUDY, 'lock', '--prepared', output / 'prepared', '--plan', output / 'study-plan',
           '--input', full / 'lock-input.json', '--output', output / 'study-lock')
    invoke('study-score', STUDY, 'score', '--prepared', output / 'prepared', '--plan', output / 'study-plan',
           '--lock', output / 'study-lock', '--scorer-input', output / 'prepared/scorer-input.json',
           '--output', output / 'study-score')
    score = load(output / 'study-score/score.json')
    assert score['policies']['exhaustive3']['completed'] == 2 and score['policies']['uniform2']['failed'] == len(rows) - 2
    checks.append('full synthetic run: batch plan equals per-source records; harness outputs lock and score through the study path')

    receipt = dict(status='passed', checks=checks, synthetic_stage_backends=True, real_model_calls=0,
                   ego4d_data_used=False, command=[sys.executable, '-B', str(Path(__file__).resolve()),
                                                   '--output', str(output), '--tokenizer-dir', str(tokenizer)])
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tokenizer-dir', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.tokenizer_dir.resolve()), indent=2))
