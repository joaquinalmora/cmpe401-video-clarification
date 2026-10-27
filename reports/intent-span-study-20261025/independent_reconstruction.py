"""Independent interval-bank, final-capacity and process-closure reconstruction."""
from collections import defaultdict
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import time

ROOT=Path(__file__).resolve().parents[2]


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def overlap(a,b):
    shared=max(0.,min(a[1],b[1])-max(a[0],b[0]))
    return shared/(a[1]-a[0]+b[1]-b[0]-shared)
def direction(a,shown):
    return 'earlier' if a[1]<=shown[0] else 'later' if a[0]>=shown[1] else 'overlap'


def bank(item):
    candidates={}
    for c in item['candidates']:
        window=(float(c['start']),float(c['end']))
        candidates.setdefault(window,dict(start=window[0],end=window[1],original_rank=c['rank'],original_score=c['score']))
    duration=float(item['duration'])
    endpoints=[0.]+[float(i) for i in range(2,151,2) if i<duration]+[duration]
    for a,b in combinations(endpoints,2):
        candidates.setdefault((a,b),dict(start=a,end=b,original_rank=None,original_score=None))
    return list(candidates.values())


def bindings(run):
    m=read(run/'manifest.json');ending=read(run/'ending.json')
    assert sha(run/'manifest.json')==read(run/'source-freeze.json')['manifest_sha256']
    for key in ['source_sha256','input_sha256','parent_provenance_sha256']:
        for path,expected in m[key].items():
            assert 'Confidential' not in Path(path).parts
            assert sha(Path(path))==expected,path
    assert ending['status']=='complete'
    assert sha(run/'experiment/result.json')==ending['result_sha256']
    state=read(run/'ledger/state.json')
    assert sha(run/'ledger/state.json')==ending['ledger_sha256']
    assert state['active_stage'] is None and state['status']=='idle'
    assert state['heavy_process_wall_seconds_used']==ending['charged_seconds']<=m['seconds_cap']
    assert sum(r['wall_seconds'] for r in state['stage_receipts'])==ending['charged_seconds']
    import psutil
    launch=read(run/'experiment/launch.json')
    owned=read(run/'experiment/owned-processes.json')+[dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time'])]
    for item in owned:
        try:
            p=psutil.Process(item['pid'])
            assert abs(p.create_time()-item['created'])>=.01 or not p.is_running() or p.status()==psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:pass
    return m,ending,len(owned)


def main():
    began=time.monotonic()
    audit=ROOT/'outputs/intent-span-coverage-main-20261025'
    m,ending,identities=bindings(audit)
    inputs,labels=read(audit/'method-inputs.json'),read(audit/'training-supervision.json')
    result=read(audit/'experiment/result.json');groups=defaultdict(list);selected={};positives={}
    for episode,item in inputs.items():
        assert labels[episode]['split']=='train';groups[item['source_video_id']].append(episode)
        candidates=bank(item);target=labels[episode]['target']
        assert len(candidates)<=2860
        encoded=json.dumps(candidates,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        recorded=result['banks'][item['source_video_id']]
        assert recorded['count']==len(candidates) and recorded['sha256']==hashlib.sha256(encoded).hexdigest()
        positives[episode]=sum(overlap([c['start'],c['end']],target)>=.5 for c in candidates)
        selected[episode]={}
        for method in ['lattice','compatible']:
            choices=[(i,c) for i,c in enumerate(candidates) if method=='lattice' or direction([c['start'],c['end']],item['shown'])==item['response']]
            options=sorted([(overlap([c['start'],c['end']],target),i,c) for i,c in choices],key=lambda v:(-v[0],v[1]))
            best=options[0] if options else None
            expected=dict(bank_index=best[1] if best else None,interval=[best[2]['start'],best[2]['end']] if best else None,iou=best[0] if best else 0.,hit=bool(best and best[0]>=.5))
            assert result['per_episode'][episode][method]==expected
            selected[episode][method]=expected
    coverage={}
    for name in ['lattice','compatible']:
        hits=sum(r[name]['hit'] for r in selected.values())
        pairs=sum(all(selected[i][name]['hit'] for i in ids) for ids in groups.values())
        coverage[name]=dict(hits=hits,episodes=len(inputs),complete_pairs=pairs,sources=len(groups))
    assert len(groups)==94 and coverage['lattice']['hits']==188 and coverage['lattice']['complete_pairs']==94
    assert result['feasibility']['passed'] and result['feasibility']['thresholds']==dict(minimum_covered_episodes=170,minimum_complete_pairs=80,diagnostic_episodes_required=8)
    capacity=ROOT/'outputs/intent-span-capacity-main-20261025'
    cm,ce,ci=bindings(capacity)
    cinputs,clabels=read(capacity/'method-inputs.json'),read(capacity/'training-supervision.json')
    cr=read(capacity/'experiment/result.json');cg=defaultdict(list);snapshot_count=0
    assert cm['source_order']==m['source_order'][:4]
    for i,item in cinputs.items():assert item==inputs[i] and clabels[i]==labels[i];cg[item['source_video_id']].append(i)
    summaries={}
    for arm in ['anchor','feedback']:
        orders=read(capacity/'experiment'/f'{arm}-orders.json')
        assert len(orders)==200 and all(len(order)==4 and set(order)==set(cg) for order in orders)
        final=None
        for epoch in [0,1,10,25,50,100,200]:
            snap=read(capacity/'experiment'/f'{arm}-epoch-{epoch:03}.json');snapshot_count+=1
            hits={}
            for episode,chosen in snap['clean'].items():
                assert [chosen['start'],chosen['end']] in [[c['start'],c['end']] for c in bank(cinputs[episode])]
                value=overlap([chosen['start'],chosen['end']],clabels[episode]['target'])
                assert math.isfinite(chosen['score'])
                assert snap['metrics']['per_episode'][episode]==dict(iou=value,hit=value>=.5)
                hits[episode]=value>=.5
            pairs=0
            for a,b in cg.values():
                assert snap['swapped'][a]==snap['clean'][b] and snap['swapped'][b]==snap['clean'][a]
                if arm=='anchor':assert snap['clean'][a]==snap['clean'][b]
                pairs+=hits[a] and hits[b]
            assert snap['metrics']['hits']==sum(hits.values()) and snap['metrics']['fully_resolved_pairs']==pairs
            if epoch==200:final=snap['metrics']
        assert cr['arms'][arm]['metrics']==final
        summaries[arm]=dict(hits=final['hits'],episodes=8,fully_resolved_pairs=final['fully_resolved_pairs'],sources=4,mean_iou=final['mean_iou'])
    assert cr['updates']==1600 and cr['epochs']==200 and cr['seed']==701
    assert cr['arms']['anchor']['initial_sha256']==cr['arms']['feedback']['initial_sha256']
    assert read(capacity/'experiment/anchor-orders.json')==read(capacity/'experiment/feedback-orders.json')
    assert cr['capacity']==dict(fully_resolved_pairs=summaries['feedback']['fully_resolved_pairs'],required_pairs=4,passed=False)
    for name,expected in cr['artifact_sha256'].items():assert sha(capacity/'experiment'/name)==expected
    receipt=dict(status='independently_reconstructed',coverage=coverage,capacity=summaries,
                 capacity_gate_passed=False,snapshots=snapshot_count,selected_intervals_checked=snapshot_count*16,
                 manifest_sha256=sha(audit/'manifest.json'),capacity_manifest_sha256=sha(capacity/'manifest.json'),
                 capacity_result_sha256=sha(capacity/'experiment/result.json'),reconstruction_sha256=sha(Path(__file__)),
                 identities_checked=identities+ci,all_owned_ended=True,
                 diagnostic_positive_candidate_counts={i:positives[i] for i in cinputs},
                 elapsed_seconds=time.monotonic()-began,encoder_localizer_calls=0,development_scored=False,confirmation_scored=False,
                 limits=['Checkpoint bytes verified without independent model deserialization/forwards; exact reload was verified by the execution worker.',
                         'TRAIN coverage and memorization do not establish held-out improvement.'])
    with (Path(__file__).parent/'independent-verification.json').open('x') as stream:json.dump(receipt,stream,indent=2);stream.write('\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
