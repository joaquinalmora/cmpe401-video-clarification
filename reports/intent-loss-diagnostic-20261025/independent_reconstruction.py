"""Independent full-logit TRAIN diagnostic reconstruction; no project/model imports."""
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parents[2]
RUN=ROOT/'outputs/intent-loss-diagnostic-main-20261025'
def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def iou(a,b):
    shared=max(0.,min(a[1],b[1])-max(a[0],b[0]))
    return shared/(a[1]-a[0]+b[1]-b[0]-shared)


def bank(item):
    rows={}
    for c in item['candidates']:
        pair=(float(c['start']),float(c['end']))
        rows.setdefault(pair,dict(start=pair[0],end=pair[1],original_rank=c['rank'],original_score=c['score']))
    points=[0.]+[float(i) for i in range(2,151,2) if i<item['duration']]+[float(item['duration'])]
    for a,b in combinations(points,2):rows.setdefault((a,b),dict(start=a,end=b,original_rank=None,original_score=None))
    return list(rows.values())


def main():
    began=time.monotonic();m=read(RUN/'manifest.json');ending=read(RUN/'ending.json')
    assert sha(RUN/'manifest.json')==read(RUN/'source-freeze.json')['manifest_sha256']
    for key in ['source_sha256','input_sha256','parent_provenance_sha256']:
        for path,expected in m[key].items():
            assert 'Confidential' not in Path(path).parts
            assert sha(Path(path))==expected
    inputs=read(RUN/'inputs/method-inputs.json');labels=read(RUN/'inputs/training-supervision.json')
    result=read(RUN/'experiment/result.json');all_rows={}
    assert len(inputs)==8 and {r['split'] for r in labels.values()}=={'train'}
    assert result['selector_forwards']==16 and result['optimizer_updates']==0 and result['encoder_localizer_calls']==0
    assert result['predictions_exact'] and result['checkpoint_states_unchanged']
    for arm in ['anchor','feedback']:
        expected=read(RUN/'inputs'/(arm+'-expected.json'))['clean'];all_rows[arm]={}
        assert set(result['logits'][arm])==set(inputs)
        for episode,item in inputs.items():
            candidates=bank(item);target=labels[episode]['target'];logits=result['logits'][arm][episode]
            assert len(logits)==len(candidates) and all(math.isfinite(v) for v in logits)
            positive=[i for i,c in enumerate(candidates) if iou([c['start'],c['end']],target)>=.5]
            negative=[i for i in range(len(candidates)) if i not in positive]
            probabilities=[math.exp(v-max(logits)) for v in logits];denominator=math.fsum(probabilities)
            ce=sum(math.log(denominator)+max(logits)-logits[i] for i in positive)/len(positive)
            ranking=sorted(range(len(logits)),key=lambda i:(-logits[i],i));selected=ranking[0]
            exact=next(i for i,c in enumerate(candidates) if [c['start'],c['end']]==target)
            row=result['episodes'][arm][episode]
            assert row['positive_count']==len(positive) and row['selected_index']==selected and row['selected_hit']==(selected in positive)
            assert row['exact_target_rank']==ranking.index(exact)+1
            assert abs(row['target_entropy']-math.log(len(positive)))<1e-12
            assert abs(row['cross_entropy']-ce)<1e-12
            assert abs(row['cross_entropy_excess']-(ce-math.log(len(positive))))<1e-12
            mass=math.fsum(probabilities[i] for i in positive)/denominator
            margin=max(logits[i] for i in positive)-max(logits[i] for i in negative)
            assert abs(row['positive_probability']-mass)<1e-12 and abs(row['best_positive_minus_negative_margin']-margin)<1e-12
            c=candidates[selected]
            assert dict(start=c['start'],end=c['end'],score=logits[selected])==expected[episode]
            assert row['selected_interval']==[c['start'],c['end']] and row['selected_duration']==c['end']-c['start']
            encoded=json.dumps(candidates,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
            assert row['bank_sha256']==hashlib.sha256(encoded).hexdigest()
            all_rows[arm][episode]=dict(source=labels[episode]['source_video_id'],target=target,**row)
    state=read(RUN/'ledger/state.json')
    assert ending['status']=='complete' and ending['result_sha256']==sha(RUN/'experiment/result.json')
    assert ending['ledger_sha256']==sha(RUN/'ledger/state.json')
    assert state['status']=='idle' and state['active_stage'] is None
    assert sum(r['wall_seconds'] for r in state['stage_receipts'])==state['heavy_process_wall_seconds_used']==ending['charged_seconds']<=120
    import psutil
    launch=read(RUN/'experiment/launch.json');owned=read(RUN/'experiment/owned-processes.json')
    owned.append(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']))
    for item in owned:
        try:
            p=psutil.Process(item['pid'])
            assert abs(p.create_time()-item['created'])>=.01 or not p.is_running() or p.status()==psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:pass
    receipt=dict(status='independently_reconstructed',arm_episodes=16,selector_forwards=16,optimizer_updates=0,
                 encoder_localizer_calls=0,source_bindings=len(m['source_sha256']),input_bindings=len(m['input_sha256']),parent_bindings=len(m['parent_provenance_sha256']),
                 identities_checked=len(owned),all_owned_ended=True,manifest_sha256=sha(RUN/'manifest.json'),result_sha256=sha(RUN/'experiment/result.json'),
                 reconstruction_sha256=sha(Path(__file__)),elapsed_seconds=time.monotonic()-began,
                 limitations=['Checkpoint file bytes verified; in-memory state identity and exact forwards were checked by the diagnostic worker.'],
                 development_scored=False,confirmation_scored=False)
    for name,value in [('independent-verification.json',receipt),('diagnostics.json',all_rows)]:
        with (Path(__file__).parent/name).open('x') as stream:json.dump(value,stream,indent=2);stream.write('\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
