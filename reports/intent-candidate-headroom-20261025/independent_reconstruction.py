"""Independently reconstruct the Oct25 TRAIN-only candidate audit; no project imports."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / 'outputs/intent-candidate-headroom-main-20261025'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def overlap(a, b):
    intersection = max(0., min(a[1], b[1])-max(a[0], b[0]))
    return intersection/(a[1]-a[0]+b[1]-b[0]-intersection)


def direction(window, shown):
    if window[1] <= shown[0]: return 'earlier'
    if window[0] >= shown[1]: return 'later'
    return 'overlap'


def main():
    began = time.monotonic()
    m, ending = read(RUN / 'manifest.json'), read(RUN / 'ending.json')
    assert sha(RUN / 'manifest.json') == read(RUN / 'source-freeze.json')['manifest_sha256']
    bindings = {**m['source_sha256'], **m['input_sha256'], **m['parent_provenance_sha256']}
    for name, expected in bindings.items():
        assert 'Confidential' not in Path(name).parts
        assert sha(Path(name)) == expected, name
    inputs, labels = read(RUN / 'method-inputs.json'), read(RUN / 'training-supervision.json')
    result = read(RUN / 'experiment/result.json')
    assert len(inputs) == len(labels) == 188
    assert {v['split'] for v in labels.values()} == {'train'}
    assert len(m['source_order']) == len(set(m['source_order'])) == 94
    rows, groups = {}, {}
    for episode, item in inputs.items():
        groups.setdefault(item['source_video_id'], []).append(episode)
        target = labels[episode]['target']
        assert direction(target, item['shown']) == item['response']
        candidates = item['candidates']
        assert len(candidates) == 10
        compatible = [c for c in candidates if direction([c['start'], c['end']], item['shown']) == item['response']]
        scored = [(overlap([c['start'], c['end']], target), c['rank'], c) for c in candidates]
        oracle = sorted(scored, key=lambda row: (-row[0], row[1]))[0][2]
        c_oracle = sorted([row for row in scored if row[2] in compatible], key=lambda row: (-row[0], row[1]))
        filter_choice = sorted(compatible, key=lambda c: -c['score'])[0] if compatible else candidates[0]
        choices = dict(original=candidates[0], filter=filter_choice, candidate_oracle=oracle,
                       compatible_oracle=c_oracle[0][2] if c_oracle else None)
        rows[episode] = {}
        for method, candidate in choices.items():
            iou = overlap([candidate['start'], candidate['end']], target) if candidate else 0.
            actual = result['per_episode'][episode]['methods'][method]
            assert actual['rank'] == (candidate['rank'] if candidate else None)
            assert actual['interval'] == ([candidate['start'], candidate['end']] if candidate else None)
            assert abs(actual['iou']-iou) < 1e-12 and actual['hit'] == (iou >= .5)
            rows[episode][method] = dict(iou=iou, hit=iou >= .5)
    assert set(groups) == set(m['source_order']) and all(len(ids) == 2 for ids in groups.values())
    metrics = {}
    for method in choices:
        hits = sum(row[method]['hit'] for row in rows.values())
        mean = sum(row[method]['iou'] for row in rows.values())/188
        pairs = sum(all(rows[i][method]['hit'] for i in ids) for ids in groups.values())
        assert result['methods'][method]['hits'] == hits
        assert abs(result['methods'][method]['mean_iou']-mean) < 1e-12
        assert result['methods'][method]['fully_covered_pairs'] == pairs
        metrics[method] = dict(hits=hits, episodes=188, fully_covered_pairs=pairs, sources=94, mean_iou=mean)
    failures = [row for row in rows.values() if not row['filter']['hit']]
    repairable = sum(row['candidate_oracle']['hit'] for row in failures)
    compatible = sum(row['compatible_oracle']['hit'] for row in failures)
    errors = dict(total=len(failures), candidate_repairable=repairable, compatible_repairable=compatible,
                  uncovered=len(failures)-repairable, covered_but_relation_excluded=repairable-compatible)
    assert result['filter_errors'] == errors
    assert result['response_counts'] == dict(Counter(v['response'] for v in inputs.values()))
    ledger = read(RUN / 'ledger/state.json')
    assert ledger['status'] == 'idle' and ledger['active_stage'] is None
    assert ending['status'] == 'complete' and ending['result_sha256'] == sha(RUN / 'experiment/result.json')
    assert ending['ledger_sha256'] == sha(RUN / 'ledger/state.json')
    assert sum(r['wall_seconds'] for r in ledger['stage_receipts']) == ending['charged_seconds'] <= 120
    import psutil
    launch = read(RUN / 'experiment/launch.json')
    identities = read(RUN / 'experiment/owned-processes.json')
    identities.append(dict(pid=launch['supervisor_pid'], created=launch['supervisor_create_time']))
    for item in identities:
        try:
            process = psutil.Process(item['pid'])
            assert abs(process.create_time()-item['created']) >= .01 or not process.is_running() or process.status() == psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            pass
    receipt = dict(status='independently_reconstructed', source_bindings=len(m['source_sha256']),
                   input_bindings=len(m['input_sha256']), parent_bindings=len(m['parent_provenance_sha256']),
                   metrics=metrics, filter_errors=errors, identities_checked=len(identities), all_owned_ended=True,
                   manifest_sha256=sha(RUN / 'manifest.json'), result_sha256=sha(RUN / 'experiment/result.json'),
                   ending_sha256=sha(RUN / 'ending.json'), reconstruction_sha256=sha(Path(__file__)),
                   elapsed_seconds=time.monotonic()-began, model_calls=0, fitting_calls=0,
                   development_scored=False, confirmation_scored=False)
    with (Path(__file__).parent / 'independent-verification.json').open('x') as stream:
        json.dump(receipt, stream, indent=2)
        stream.write('\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
