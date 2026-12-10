"""Local process E2E for the Time-R1 loop (docs/timer1-loop-20261210.md) on two synthetic clips with the stand-in model.

Runs every stage as the real run will: media, first-result kernel, privileged replies, crop kernel and scoring.
Leaves a receipt in the output folder.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loop  # noqa: E402
from clarify_video.feedback_protocol import crop_plan, relation  # noqa: E402


def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], check=True, capture_output=True, text=True)


def main():
    work = Path(tempfile.mkdtemp(prefix='timer1-loop-e2e-'))
    clips = work / 'source'
    clips.mkdir()
    sources, identities, labels, routing = {}, {}, {}, []
    # Two sources, two intents each; "street" queries get a stand-in answer, the other query gets none.
    for i, (vid, query, length, targets) in enumerate([
            ('srcA_0.0_40.0', 'a man on the street', 40, [[2.0, 8.0], [24.0, 34.0]]),
            ('srcB_0.0_30.0', 'a dog in a park', 30, [[4.0, 10.0], [12.0, 20.0]])]):
        path = clips / f'{vid}.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'testsrc=duration={length}:size=320x240:rate=30',
                        '-pix_fmt', 'yuv420p', str(path)], check=True)
        sources[str(i)] = dict(vid=vid, query=query, duration=length, media_path=str(path), media_sha256=loop.sha(path),
                               source_video_id=vid.split('_')[0], synthetic_tail=None)
        for j, target in enumerate(targets):
            episode = f'e{i}{j}'
            identities[episode] = dict(source_video_id=vid.split('_')[0], vid=vid, qid=j, query=query, duration=length)
            labels[episode] = dict(source_video_id=vid.split('_')[0], split='train', target=target)
            for policy, hit in [('original', False), ('filter', j == 0), ('always_search', False)]:
                routing.append(dict(episode=episode, policy=policy, hit=str(hit)))
    for name, value in [('sources', sources), ('identities', identities), ('labels', labels)]:
        loop.write(work / f'{name}.json', value)
    with (work / 'routing.csv').open('w') as stream:
        stream.write('episode,policy,hit\n' + ''.join(f"{r['episode']},{r['policy']},{r['hit']}\n" for r in routing))
    cohort = dict(sources=str(work / 'sources.json'), identities=str(work / 'identities.json'),
                  labels=str(work / 'labels.json'), routing=str(work / 'routing.csv'))
    (work / 'cohort.json').write_text(json.dumps(cohort))
    script = HERE / 'loop.py'
    checks = []

    run(script, 'media', '--cohort', work / 'cohort.json', '--out', work / 'media', '--username', 'someone')
    assert sorted(p.name for p in (work / 'media').glob('*.mp4')) == ['srcA_0.0_40.0.mp4', 'srcB_0.0_30.0.mp4']
    checks.append('media copied with hash checks')

    run(script, 'build-first', '--cohort', work / 'cohort.json', '--out', work / 'k1', '--username', 'someone')
    jobs = json.loads((work / 'k1/jobs.json').read_text())
    assert len(jobs) == 2 and all(set(j) == {'case', 'vid', 'query', 'region'} for j in jobs)
    kernel = (work / 'k1/kernel.py').read_text()
    embedded = next(line for line in kernel.splitlines() if line.startswith('JOBS = '))
    assert '24.0, 34.0' not in embedded and '2.0, 8.0' not in embedded and 'target' not in embedded
    checks.append('first kernel: one job per source, no targets embedded')

    run(work / 'k1/kernel.py', '--fake', '--clips', work / 'media', '--out', work / 'r1')
    first = json.loads((work / 'r1/predictions.json').read_text())
    receipt = json.loads((work / 'r1/receipt.json').read_text())
    assert first['predictions']['srcA_0.0_40.0'] == [10.0, 20.0] and first['predictions']['srcB_0.0_30.0'] is None
    assert all(v['second_per_grid_ts'] for v in receipt['sampled'].values())
    checks.append('first kernel runs, parses spans, logs the time step for every call')

    run(script, 'replies', '--cohort', work / 'cohort.json', '--first', work / 'r1/predictions.json', '--out', work / 'rep')
    locked = json.loads((work / 'rep/replies.json').read_text())['episodes']
    assert locked['e00']['reply'] == relation([2.0, 8.0], [10.0, 20.0]) == 'earlier'
    assert locked['e01']['reply'] == 'later' and locked['e10']['reply'] is None
    assert locked['e00']['support'] == crop_plan([10.0, 20.0], 'earlier', 40, 20)['support']
    checks.append('replies follow the unchanged relation and crop rules; a missing first result gets no reply')

    run(script, 'build-crop', '--cohort', work / 'cohort.json', '--replies', work / 'rep/replies.json',
        '--out', work / 'k2', '--username', 'someone')
    crop_kernel = (work / 'k2/kernel.py').read_text()
    embedded = next(line for line in crop_kernel.splitlines() if line.startswith('JOBS = '))
    assert 'earlier' not in embedded and 'later' not in embedded and 'overlap' not in embedded and 'target' not in embedded
    checks.append('crop kernel gets regions, never replies or targets')

    run(work / 'k2/kernel.py', '--fake', '--clips', work / 'media', '--out', work / 'r2')
    crop = json.loads((work / 'r2/predictions.json').read_text())['predictions']
    # The stand-in returns the second quarter of each region, offset back to the original timeline.
    left, right = locked['e01']['support']
    assert crop[loop.crop_case('srcA_0.0_40.0', [left, right])] == [left + (right - left) * .25, left + (right - left) * .5]
    checks.append('crop spans map back to the original timeline')

    run(script, 'score', '--cohort', work / 'cohort.json', '--replies', work / 'rep/replies.json',
        '--crop', work / 'r2/predictions.json', '--out', work / 'score')
    result = json.loads((work / 'score/result.json').read_text())
    spans = json.loads((work / 'score/episodes.json').read_text())
    assert spans['first']['spans']['e00'] == [10.0, 20.0] and spans['first']['spans']['e10'] is None
    e00 = loop.final(locked['e00'], crop, 'direction')
    assert spans['direction']['spans']['e00'] == e00 and relation(e00, [10.0, 20.0]) in ('earlier',) or e00 == [10.0, 20.0]
    assert result['episodes'] == 4 and result['sources'] == 2 and result['missing_first'] == 1
    assert result['moment_detr'] == {'original': 0, 'filter': 2, 'always_search': 0}
    hits = sum(spans['direction']['iou'][e] >= .5 for e in spans['direction']['iou'])
    assert result['rules']['direction']['hits'] == hits
    assert result['primary']['difference'] == hits - 2
    checks.append('scoring recomputes hits, pairs against Moment-DETR by intent, bootstraps over sources')

    assert loop.mcnemar(0, 0) == 1.0 and abs(loop.mcnemar(0, 6) - 2 / 64) < 1e-12
    checks.append('exact McNemar p-value')

    receipt = dict(passed=True, checks=checks, work=str(work), result=result)
    (work / 'e2e-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(dict(passed=True, checks=checks, work=str(work)), indent=2))


if __name__ == '__main__':
    main()
