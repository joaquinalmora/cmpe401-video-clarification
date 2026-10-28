"""Synthetic process proof for the access-independent M4 NLQ study path.

The fixture follows the public Ego4D NLQ schema; it is not Ego4D data and no
model, media or credential is an input. Failure cases written before the code:
- source/clip/query choice depends on file order, query text, targets or
  exclusions other than identity, or silently replaces a missing choice;
- fewer than 100 permissible sources or 30 eligible rows is not closed;
- a straddling/later target is truncated or a bad mapping/timestamp passes;
- targets or target-derived screening fields reach the method manifest;
- coarse planning sees predictions, or uniform/exhaustive windows drift;
- window-local endpoints are mapped differently from the coordinator, exact
  duplicates are double-counted, or failed/unattempted work becomes a pool;
- a lock covers foreign, missing or extra sources/windows;
- scoring opens a different scorer input or plan, hides failed sources from the
  planned denominator, or reports a point estimate for an incomplete cohort;
- outputs are overwritten, inputs mutated, or the download plan contains
  secrets or executes anything;
- the pre-freeze schema report leaks identities, query text or targets, or
  hides clip-coordinate/mapping assumptions that would close every source;
- a query over the CLIP 30-token limit is screened eligible, truncated or
  replaced, or the tokenizer identity is not bound in the freeze.
Run with the model environment's interpreter (ftfy, regex) and pass the vendored
CLIP tokenizer directory as the first argument's companion --tokenizer-dir.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'scripts/nlq_study.py'
LONG = 'where did i put the ' + 'very ' * 40 + 'small cup?'  # over 30 CLIP BPE tokens, under 500 characters
NS = 'CMPE401-M4-v1/'


def order(kind, value):
    return hashlib.sha256((NS + kind + '/' + value).encode()).hexdigest()


def query(start, end, text='where did I put the cup?', clip_offset=1000.0):
    return dict(clip_start_sec=start, clip_end_sec=end, video_start_sec=clip_offset + start,
                video_end_sec=clip_offset + end, video_start_frame=0, video_end_frame=0,
                template='Objects: Where is object X?', query=text, slot_x='cup', verb_x='put',
                slot_y=None, verb_y=None, raw_tags=[])


def clip(uid, duration, annotations, clip_offset=1000.0):
    return dict(clip_uid=uid, video_start_sec=clip_offset, video_end_sec=clip_offset + duration,
                video_start_frame=0, video_end_frame=0, clip_start_sec=0.0, clip_end_sec=duration,
                clip_start_frame=0, clip_end_frame=int(duration * 30), source_clip_uid='src-' + uid,
                annotations=annotations)


def fixture(count, excluded, eligible_limit=None):
    """Build videos whose dispositions are set by independently computed frozen rank."""
    ids = ['synthetic-video-%03d' % i for i in range(count)]
    frozen = sorted([v for v in ids if v not in excluded], key=lambda v: order('source', v))[:100]
    rank = {v: i for i, v in enumerate(frozen)}
    videos, expected = [], {}
    for video in ids:
        i = rank.get(video, 200)
        kind = ['missing_clip', 'missing_query', 'empty_query', 'clip_too_short', 'invalid_annotation',
                'inconsistent_mapping', 'target_outside_prefix', 'target_outside_prefix'][i] if i < 8 else 'eligible'
        if i == 14:
            kind = 'query_over_token_limit'
        if eligible_limit is not None and i >= 8 + eligible_limit and i < 100:
            kind = 'target_outside_prefix'
        if kind == 'missing_clip':
            videos.append(dict(video_uid=video, split='val', clips=[]))
            expected[video] = (kind, None, None)
            continue
        clips = []
        for c in range(3 if 8 <= i < 14 else 1):
            uid = '%s-clip-%d' % (video, c)
            annotations = [dict(annotation_uid='%s-ann-%d' % (uid, a),
                                language_queries=[query(310, 320) for _ in range(2)]) for a in range(2)]
            clips.append(clip(uid, 480.0, annotations))
        chosen = min(clips, key=lambda c: order('clip', c['clip_uid']))
        keys = [(a, q) for a in range(2) for q in range(2)]
        a, q = min(keys, key=lambda k: order('query', chosen['annotations'][k[0]]['annotation_uid'] + '/' + str(k[1])))
        target = chosen['annotations'][a]['language_queries']
        query_id = chosen['annotations'][a]['annotation_uid'] + '/' + str(q)
        if kind == 'missing_query':
            chosen['annotations'] = []
            query_id = None
        elif kind == 'empty_query':
            target[q] = query(10, 20, text='  ')
        elif kind == 'clip_too_short':
            chosen.update(clip(chosen['clip_uid'], 299.5, chosen['annotations']))
            target[q] = query(10, 20)
        elif kind == 'invalid_annotation':
            target[q] = query(30, 30)
        elif kind == 'inconsistent_mapping':
            target[q] = query(10, 20) | dict(video_start_sec=1005.0)
        elif kind == 'target_outside_prefix':
            target[q] = query(295, 305) if i == 6 else query(301, 320)
        elif kind == 'query_over_token_limit':
            target[q] = query(10, 20, text=LONG)
        else:
            start = 10 + i if i % 2 == 0 else 150 + i  # wholly inside window 0 or window 1 only
            target[q] = query(start, start + 20, text='where was the cup %d?' % i)
        videos.append(dict(video_uid=video, split='val', clips=clips))
        expected[video] = (kind, chosen['clip_uid'], query_id)
    release = dict(version='v2', date='synthetic', description='public-schema fixture', manifest='none', videos=videos)
    return release, frozen, expected


def run(output, tokenizer):
    output.mkdir(parents=True, exist_ok=False)
    checks = []

    def invoke(name, *args, success=True):
        proc = subprocess.run([sys.executable, '-I', '-B', str(CLI), *map(str, args)], capture_output=True,
                              text=True, timeout=60, env=os.environ | {'PYTHONDONTWRITEBYTECODE': '1'})
        (output / (name + '.log')).write_text(proc.stdout + proc.stderr)
        assert (proc.returncode == 0) == success, name + '\n' + proc.stdout + proc.stderr
        return proc

    def write(name, value):
        path = output / name
        path.write_text(json.dumps(value, indent=1, allow_nan=False) + '\n')
        return path

    def load(path):
        return json.loads(Path(path).read_text())

    def digest(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    excluded = sorted(['synthetic-video-%03d' % i for i in range(130)], key=lambda v: order('source', v))[3:8]
    release, frozen, expected = fixture(130, excluded)
    annotations, exclusions = write('nlq_val.json', release), write('exclusions.json', excluded)
    before = digest(annotations)
    invoke('schema', 'schema-report', '--annotations', annotations, '--tokenizer-dir', tokenizer, '--output', output / 'schema')
    report = load(output / 'schema/schema-report.json')
    assert report['videos'] == 130 and report['clips'] == 129 + 2 * 6 and report['clip_start_nonzero'] == 0
    assert report['queries'] == 4 * report['clips'] - 4 and report['blank_or_missing_query_text'] == 1
    assert report['clips_at_least_prefix'] == report['clips'] - 1 and report['query_mapping_residual_over_tolerance'] == 1
    assert report['annotation_sha256'] == before and report['top_level_keys'] == sorted(release)
    raw = (output / 'schema/schema-report.json').read_text()
    assert 'synthetic-video' not in raw and 'cup' not in raw and 'annotation_uid' in raw
    assert report['queries_over_token_limit'] == 1 and report['token_limit'] == 30
    checks.append('aggregate schema report checks coordinate/mapping assumptions without identities, query text or targets')
    prep = output / 'prepared'
    invoke('prepare', 'prepare', '--annotations', annotations, '--release', 'v2-synthetic',
           '--exclusions', exclusions, '--tokenizer-dir', tokenizer, '--output', prep)
    assert digest(annotations) == before
    freeze, screening = load(prep / 'freeze.json'), load(prep / 'screening.json')
    manifest, scorer = load(prep / 'method-manifest.json'), load(prep / 'scorer-input.json')
    assert freeze['status'] == 'eligible_cohort_frozen' and freeze['annotation_sha256'] == before
    assert [r['source_id'] for r in screening['rows']] == frozen and not set(frozen) & set(excluded)
    for row in screening['rows']:
        kind, clip_uid, query_id = expected[row['source_id']]
        assert (row['disposition'], row['clip_uid'], row['query_id']) == (kind, clip_uid, query_id), row
    counts = freeze['disposition_counts']
    assert counts['eligible'] == 91 and counts['query_over_token_limit'] == 1 and counts['target_outside_prefix'] == 2
    assert sum(counts.values()) == 100 and LONG not in json.dumps(manifest)
    vendor = Path(tokenizer)
    assert freeze['tokenizer']['simple_tokenizer_sha256'] == digest(vendor / 'simple_tokenizer.py')
    assert freeze['tokenizer']['bpe_vocab_sha256'] == digest(vendor / 'bpe_simple_vocab_16e6.txt.gz')
    assert freeze['tokenizer']['token_limit'] == 30 and set(freeze['tokenizer']['packages']) == {'ftfy', 'regex'}
    assert freeze['method_manifest_sha256'] == digest(prep / 'method-manifest.json')
    assert freeze['scorer_input_sha256'] == digest(prep / 'scorer-input.json')
    checks.append('100 identity-hashed sources, clip/query choices, exclusions and all 9 dispositions (incl. 30-token limit) match an independent reimplementation')

    text = json.dumps(manifest)
    assert all(set(r) == {'source_id', 'clip_uid', 'query_id', 'query', 'prefix'} for r in manifest['rows'])
    assert 'clip_start_sec' not in text and 'target' not in text and 'disposition' not in text
    assert [r['source_id'] for r in manifest['rows']] == [r['source_id'] for r in scorer['rows']]
    r = frozen.index(scorer['rows'][0]['source_id'])
    assert scorer['rows'][0]['target'] == ([10 + r, 30 + r] if r % 2 == 0 else [150 + r, 170 + r])
    checks.append('method manifest carries only identities, query and fixed [0,300] prefix; targets stay in scorer input')

    shuffled = copy.deepcopy(release)
    random.Random(7).shuffle(shuffled['videos'])
    for video in shuffled['videos']:
        for c in video['clips']:
            random.Random(8).shuffle(c['annotations'])
            for a in c['annotations']:
                for q in a['language_queries']:
                    q.update(query=q['query'][::-1] if q['query'].strip() else q['query'],
                             clip_start_sec=q['clip_start_sec'] + 1, video_start_sec=q['video_start_sec'] + 1)
    invoke('prepare-shuffled', 'prepare', '--annotations', write('shuffled.json', shuffled), '--release', 'v2-synthetic',
           '--exclusions', exclusions, '--tokenizer-dir', tokenizer, '--output', output / 'shuffled')
    again = load(output / 'shuffled/screening.json')
    assert [(r['source_id'], r['clip_uid'], r['query_id']) for r in again['rows']] == \
           [(r['source_id'], r['clip_uid'], r['query_id']) for r in screening['rows']]
    checks.append('choices are invariant to file order, annotation order, query text and target edits')

    size = next(n for n in range(99, 130) if n - sum(int(v[-3:]) < n for v in excluded) == 99)
    small, _, _ = fixture(size, excluded)
    invoke('prepare-unsupported', 'prepare', '--annotations', write('small.json', small), '--release', 'v2-synthetic',
           '--exclusions', exclusions, '--tokenizer-dir', tokenizer, '--output', output / 'unsupported')
    closed = load(output / 'unsupported/freeze.json')
    assert closed['status'] == 'closed_unsupported_universe' and closed['permissible_sources'] == 99
    assert not (output / 'unsupported/method-manifest.json').exists() and not (output / 'unsupported/scorer-input.json').exists()
    thin, _, _ = fixture(130, excluded, eligible_limit=30)  # rank 14 is over the token limit: 29 eligible
    invoke('prepare-thin', 'prepare', '--annotations', write('thin.json', thin), '--release', 'v2-synthetic',
           '--exclusions', exclusions, '--tokenizer-dir', tokenizer, '--output', output / 'thin')
    closed = load(output / 'thin/freeze.json')
    assert closed['status'] == 'closed_insufficient_eligible' and closed['disposition_counts']['eligible'] == 29
    assert (output / 'thin/screening.json').exists() and not (output / 'thin/method-manifest.json').exists()
    checks.append('99 permissible sources and 29 eligible rows close without redraw, keeping the screening table')

    rows = manifest['rows']
    coarse = {}
    for i, row in enumerate(rows):
        media = dict(status='acquired', video_sha256=hashlib.sha256(row['source_id'].encode()).hexdigest())
        relevance = [[.1, .9, .8], [.7, .2, .7], [.3, .3, .3]][i % 3]
        coarse[row['source_id']] = dict(media=media, coarse=dict(status='complete', encoder_sha256='e' * 64, relevance=relevance))
    coarse[rows[3]['source_id']]['coarse'] = dict(status='failed', reason='synthetic encoder failure')
    coarse[rows[4]['source_id']] = dict(media=dict(status='failed', stage='decode', reason='synthetic decode failure'))
    coarse[rows[5]['source_id']] = dict(media=dict(status='unattempted'))
    coarse[rows[8]['source_id']]['coarse'] = dict(status='unattempted')
    plan_input = write('plan-input.json', dict(checkpoint_sha256='c' * 64, sources=coarse))
    invoke('plan', 'plan', '--prepared', prep, '--input', plan_input, '--output', output / 'plan')
    plan = load(output / 'plan/plan.json')
    windows = {r['source_id']: r for r in plan['rows']}
    assert windows[rows[0]['source_id']]['policies']['coarse2']['windows'] == [1, 2]
    assert windows[rows[1]['source_id']]['policies']['coarse2']['windows'] == [0, 2]
    assert windows[rows[2]['source_id']]['policies']['coarse2']['windows'] == [0, 1]
    assert all(r['policies']['uniform2'].get('windows') in ([0, 2], None) for r in plan['rows'])
    assert windows[rows[3]['source_id']]['policies']['coarse2']['status'] == 'failed'
    assert windows[rows[3]['source_id']]['physical_windows'] == [0, 1, 2]
    assert windows[rows[4]['source_id']]['physical_windows'] == [] and windows[rows[5]['source_id']]['status'] == 'unattempted'
    assert windows[rows[8]['source_id']]['policies']['coarse2']['status'] == 'unattempted'
    assert windows[rows[8]['source_id']]['policies']['uniform2']['status'] == 'planned'
    assert plan['freeze_sha256'] == digest(prep / 'freeze.json')
    leaky = copy.deepcopy(coarse)
    leaky[rows[0]['source_id']]['media']['target'] = [10, 30]
    invoke('deny-plan-extra-field', 'plan', '--prepared', prep, '--input',
           write('plan-leaky.json', dict(checkpoint_sha256='c' * 64, sources=leaky)), '--output', output / 'plan-leaky', success=False)
    invoke('deny-plan-missing', 'plan', '--prepared', prep, '--input',
           write('plan-missing.json', dict(checkpoint_sha256='c' * 64, sources={k: v for k, v in list(coarse.items())[1:]})),
           '--output', output / 'plan-missing', success=False)
    invoke('deny-plan-overwrite', 'plan', '--prepared', prep, '--input', plan_input, '--output', output / 'plan', success=False)
    checks.append('window plans lock from coarse relevance alone; coarse/media failures and unattempted media stay explicit')

    results = {}
    for i, row in enumerate(rows):
        entry = windows[row['source_id']]
        target = scorer['rows'][i]['target']
        out = {}
        for w in entry['physical_windows']:
            offset = [0, 120, 240][w]
            local = [max(0.0, target[0] - offset), min([150, 150, 60][w], target[1] - offset)]
            hit = w == (0 if target[1] <= 150 else 1)
            out[str(w)] = dict(status='complete', candidates=[
                dict(start=local[0], end=local[1], score=.9) if hit else dict(start=0, end=1, score=.9),
                dict(start=0, end=1, score=.5)])
        results[row['source_id']] = out
    results[rows[6]['source_id']]['2'] = dict(status='failed', reason='synthetic localizer failure')
    results[rows[7]['source_id']]['1'] = dict(status='unattempted')
    results[rows[9]['source_id']]['0'] = dict(status='unattempted')
    results[rows[9]['source_id']]['2'] = dict(status='failed', reason='synthetic localizer failure')
    lock_input = write('lock-input.json', dict(windows=results))
    invoke('lock', 'lock', '--prepared', prep, '--plan', output / 'plan', '--input', lock_input, '--output', output / 'lock')
    lock = load(output / 'lock/lock.json')
    pools = {r['source_id']: r['policies'] for r in lock['rows']}
    first = pools[rows[0]['source_id']]
    assert first['coarse2']['status'] == 'complete' and first['exhaustive3']['status'] == 'complete'
    assert len(first['exhaustive3']['candidates']) == 4, 'exact duplicate [0,1] candidates must merge'
    assert pools[rows[6]['source_id']]['uniform2']['status'] == 'failed'
    assert pools[rows[7]['source_id']]['exhaustive3']['status'] == 'unattempted'
    assert pools[rows[4]['source_id']]['uniform2']['status'] == 'failed'
    assert {p: s['status'] for p, s in pools[rows[9]['source_id']].items()} == dict.fromkeys(pools[rows[9]['source_id']], 'failed'), \
        'any failed window fails the policy regardless of window order'
    for name, bad in [('extra-window', {rows[4]['source_id']: {'0': results[rows[0]['source_id']]['0']}}),
                      ('missing-window', {rows[0]['source_id']: {'1': results[rows[0]['source_id']]['1']}}),
                      ('target-field', {rows[0]['source_id']: results[rows[0]['source_id']] | {'0': dict(status='complete', candidates=[dict(start=0, end=1, score=.5, target=True)])}})]:
        invoke('deny-lock-' + name, 'lock', '--prepared', prep, '--plan', output / 'plan', '--input',
               write('lock-' + name + '.json', dict(windows=results | bad)), '--output', output / ('lock-' + name), success=False)
    checks.append('coordinator-mapped pools merge exact duplicates; failed/unattempted windows propagate; foreign or privileged results refused')

    tampered = copy.deepcopy(scorer)
    tampered['rows'][0]['target'] = [0, 300]
    forged = output / 'prepared-forged'
    forged.mkdir()
    for name in ['screening.json', 'method-manifest.json']:
        (forged / name).write_bytes((prep / name).read_bytes())
    forged_scorer = write('prepared-forged/scorer-input.json', tampered)
    write('prepared-forged/freeze.json', freeze | dict(scorer_input_sha256=digest(forged_scorer)))
    invoke('deny-score-forged-freeze', 'score', '--prepared', forged, '--plan', output / 'plan', '--lock', output / 'lock',
           '--scorer-input', forged_scorer, '--output', output / 'score-forged', success=False)
    invoke('deny-score-tampered', 'score', '--prepared', prep, '--plan', output / 'plan', '--lock', output / 'lock',
           '--scorer-input', write('tampered-scorer.json', tampered), '--output', output / 'score-tampered', success=False)
    invoke('score', 'score', '--prepared', prep, '--plan', output / 'plan', '--lock', output / 'lock',
           '--scorer-input', prep / 'scorer-input.json', '--output', output / 'score')
    score = load(output / 'score/score.json')
    planned = len(rows)
    for policy, summary in score['policies'].items():
        assert summary['planned'] == planned
        assert summary['completed'] + summary['failed'] + summary['unattempted'] == planned
        assert summary['unattempted'] >= 1 and summary['status'] == 'incomplete' and 'hit_rate' not in summary['iou_0_5']
        low, high = summary['iou_0_5']['planned_bounds']
        assert low == summary['iou_0_5']['hits'] / planned and high == (summary['iou_0_5']['hits'] + summary['unattempted']) / planned
    expected_hits = {'coarse2': 0, 'uniform2': 0, 'exhaustive3': 0}
    for i, row in enumerate(rows):
        hit_window = 0 if scorer['rows'][i]['target'][1] <= 150 else 1
        for policy, state in pools[row['source_id']].items():
            if state['status'] == 'complete':
                expected_hits[policy] += hit_window in state['windows']
    assert {p: s['iou_0_5']['hits'] for p, s in score['policies'].items()} == expected_hits
    pair = score['paired']['coarse2_vs_uniform2']
    assert pair['rescues'] - pair['harms'] == pair['difference_hits'] and pair['bootstrap']['resamples'] == 10000
    assert score['logical_cost']['uniform2']['fine_frames_per_source'] == 105
    assert score['logical_cost']['exhaustive3']['fine_frames_per_source'] == 180
    assert score['logical_cost']['coarse2']['attempted_totals']['coarse_frames'] == 150 * (len(rows) - 3), \
        'coarse work on failed coarse stages is still charged'
    assert score['logical_cost']['uniform2']['attempted_totals']['fine_calls'] > score['logical_cost']['uniform2']['completed_totals']['fine_calls']
    invoke('score-repeat', 'score', '--prepared', prep, '--plan', output / 'plan', '--lock', output / 'lock',
           '--scorer-input', prep / 'scorer-input.json', '--output', output / 'score-repeat')
    assert load(output / 'score-repeat/score.json') == score
    checks.append('scorer binds frozen inputs, counts failures in the planned denominator, gives bounds when incomplete and reproduces its bootstrap')

    invoke('download-plan', 'download-plan', '--prepared', prep, '--release', 'v2_1', '--profile', 'ego4d',
           '--output', output / 'download-plan')
    commands = load(output / 'download-plan/commands.json')
    uid_file = output / 'download-plan/clip-uids.txt'
    uids = uid_file.read_text().split()
    assert commands['executed'] is False and uids == [r['clip_uid'] for r in manifest['rows']] and len(uids) == 91
    annotations_cmd, clips_cmd = commands['commands']
    assert annotations_cmd[annotations_cmd.index('--datasets') + 1] == 'annotations'
    assert annotations_cmd[annotations_cmd.index('--benchmarks') + 1] == 'EM', 'NLQ ships under the EM benchmark'
    assert clips_cmd[clips_cmd.index('--datasets') + 1] == 'clips' and '--video_uids' not in clips_cmd
    assert clips_cmd[clips_cmd.index('--video_uid_file') + 1] == str(uid_file)
    assert all(c[0] == 'ego4d' and '-y' not in c and c[c.index('--version') + 1] == 'v2_1' for c in commands['commands'])
    assert 'secret' not in json.dumps(commands).lower() and commands['clip_uid_file_sha256'] == digest(uid_file)
    checks.append('download plan writes the eligible lowercase clip UID file and Ego4D CLI 1.7.3 commands; executes nothing')

    receipt = dict(status='passed', checks=checks, synthetic_fixture=True, real_model_calls=0,
                   ego4d_data_used=False, command=[sys.executable, '-B', str(Path(__file__).resolve()), '--output', str(output)])
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tokenizer-dir', type=Path, required=True,
                        help='vendored CLIP tokenizer directory (Moment-DETR run_on_video/clip at b7e553ac)')
    args = parser.parse_args()
    print(json.dumps(run(args.output.resolve(), args.tokenizer_dir.resolve()), indent=2))
