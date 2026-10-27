"""Independently check every frozen-hidden readout inequality; no solver/model forwards."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
RUN=ROOT/'outputs/intent-readout-probe-main-20261025'
RESPONSES=['earlier','later','overlap']
def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def iou(a,b):
    intersection=max(0.,min(a[1],b[1])-max(a[0],b[0]))
    return intersection/(a[1]-a[0]+b[1]-b[0]-intersection)


def main():
    began=time.monotonic();m=read(RUN/'manifest.json');ending=read(RUN/'ending.json')
    assert sha(RUN/'manifest.json')==read(RUN/'source-freeze.json')['manifest_sha256']
    for key in ['source_sha256','input_sha256','parent_provenance_sha256']:
        for name,expected in m[key].items():
            assert 'Confidential' not in Path(name).parts
            assert sha(Path(name))==expected
    result=read(RUN/'experiment/result.json');data=read(RUN/'experiment/hidden-features.json');cases=read(RUN/'experiment/cases.json')
    inputs=read(RUN/'normalization/inputs/method-inputs.json');labels=read(RUN/'normalization/inputs/training-supervision.json')
    assert len(inputs)==len(labels)==len(cases)==8 and len(data)==4
    assert {v['split'] for v in labels.values()}=={'train'}
    assert result['hidden_sha256']==sha(RUN/'experiment/hidden-features.json') and result['cases_sha256']==sha(RUN/'experiment/cases.json')
    weights=np.asarray(result['optimization']['weights'],dtype='float64');assert weights.shape==(3,32)
    assert np.isfinite(weights).all() and np.max(np.abs(weights))<=1000
    residual64=[];residual32=[];hits={}
    for case in cases:
        episode=case['episode'];item=inputs[episode];target=labels[episode]['target'];source=item['source_video_id']
        bank=data[source]['bank'];features=np.asarray(data[source]['hidden'],dtype='float64')
        assert features.shape==(len(bank),32) and np.isfinite(features).all()
        assert [bank[case['target_index']]['start'],bank[case['target_index']]['end']]==target
        negative=[i for i,c in enumerate(bank) if iou([c['start'],c['end']],target)<.5]
        assert negative==case['negative_indices'] and source==case['source'] and case['response']==item['response']
        channel=RESPONSES.index(case['response']);scores=features@weights[channel]
        fp32=features.astype('float32')@weights[channel].astype('float32')
        residual64.extend((scores[case['target_index']]-scores[negative]).tolist())
        residual32.extend((fp32[case['target_index']]-fp32[negative]).tolist())
        interval=result['witness_intervals'][episode]
        assert interval in [[c['start'],c['end']] for c in bank] and iou(interval,target)>=.5
        hits[episode]=True
    assert len(residual64)==20646 and min(residual64)>=1-1e-6 and min(residual32)>=.99
    assert result['minimum_margin_torch_float32']>=.99 and result['witness_hits']==8 and result['witness_pairs']==4
    assert result['solver_calls']==1 and result['sgd_updates']==0 and result['representation_unchanged'] and result['old_predictions_exact']
    state=read(RUN/'ledger/state.json')
    assert ending['status']=='complete' and ending['result_sha256']==sha(RUN/'experiment/result.json')
    assert ending['ledger_sha256']==sha(RUN/'ledger/state.json') and state['status']=='idle' and state['active_stage'] is None
    assert state['heavy_process_wall_seconds_used']==ending['charged_seconds']<=600
    assert sum(r['wall_seconds'] for r in state['stage_receipts'])==ending['charged_seconds']
    import psutil
    launch=read(RUN/'experiment/launch.json');owned=read(RUN/'experiment/owned-processes.json')
    owned.append(dict(pid=launch['supervisor_pid'],created=launch['supervisor_create_time']))
    for item in owned:
        try:
            p=psutil.Process(item['pid'])
            assert abs(p.create_time()-item['created'])>=.01 or not p.is_running() or p.status()==psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:pass
    warnings=result['optimization']['solver_warnings']
    assert any('Using default' in w and 'parallel' in w for w in warnings)
    receipt=dict(status='witness_independently_verified_with_protocol_deviation',constraints_checked=len(residual64),
                 minimum_margin_float64=min(residual64),minimum_margin_float32=min(residual32),
                 l1_norm=float(np.abs(weights).sum()),maximum_absolute_coefficient=float(np.abs(weights).max()),
                 hits=8,source_pairs=4,all_owned_ended=True,identities_checked=len(owned),
                 source_bindings=len(m['source_sha256']),input_bindings=len(m['input_sha256']),parent_bindings=len(m['parent_provenance_sha256']),
                 result_sha256=sha(RUN/'experiment/result.json'),manifest_sha256=sha(RUN/'manifest.json'),reconstruction_sha256=sha(Path(__file__)),
                 selector_forwards=0,solver_calls=0,elapsed_seconds=time.monotonic()-began,
                 protocol_deviation='SciPy bridge rejected parallel=off and retained default parallel mode; threads=2 was accepted. Original warnings/receipts are preserved.',
                 limits=['This verifies a TRAIN capacity witness, not generalization or the failed original gate.',
                         'L1 optimality is solver-reported; every feasible inequality was independently checked.',
                         'Hidden inference/state identity was checked by the original worker; no new model forward occurred.'])
    with (Path(__file__).parent/'independent-verification.json').open('x') as stream:json.dump(receipt,stream,indent=2);stream.write('\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':main()
