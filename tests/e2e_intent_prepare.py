"""Synthetic CLI contract: source grouping and target freeze precede predictions."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def invoke(*args,ok=True):
    result=subprocess.run([sys.executable,'-I','-S','-B',str(ROOT/'scripts/prepare_intent_study.py'),*map(str,args)],capture_output=True,text=True)
    if ok:assert result.returncode==0,result.stderr
    else:assert result.returncode!=0,'Unsafe input accepted'
    return result

def run():
    with tempfile.TemporaryDirectory(prefix='intent-prepare-e2e-') as directory:
        base=Path(directory);annotations=base/'highlight_train_release.jsonl';excluded=base/'exclusions.json'
        rows=[]
        for i in range(410):
            for q in range(2):rows.append(dict(qid=i*2+q,vid=f'source-{i:03}_0.0_20.0',query=f'synthetic query {q}',duration=20.,relevant_windows=[[0.,2.],[8.,10.],[16.,18.],[8.,10.]]))
        annotations.write_text(''.join(json.dumps(r)+'\n' for r in rows));excluded.write_text(json.dumps(dict(scope='all_prior_planned_source_groups',source_ids=['source-000','source-001'],input_sha256={},synthetic=True)))
        first=base/'first';invoke('plan','--annotations',annotations,'--exclusions',excluded,'--output',first)
        m=json.loads((first/'manifest.json').read_text());selected=m['rows'];ids=[r['source_video_id'] for r in selected]
        assert len(selected)==400 and len(set(ids))==400 and not set(ids)&{'source-000','source-001'}
        assert {s:sum(r['split']==s for r in selected) for s in ['train','development','confirmation']}==dict(train=200,development=80,confirmation=120)
        assert all(len(r['intended_pair'])==2 and r['intended_pair'][1][0]-r['intended_pair'][0][1]>=2 for r in selected)
        assert m['predictions_read'] is False and m['scientific_fitting_started'] is False and m['activation_required'] is True
        assert m['annotation_sha256']==hashlib.sha256(annotations.read_bytes()).hexdigest()
        annotations.write_text(''.join(json.dumps(dict(r,relevant_windows=list(reversed(r['relevant_windows']))))+'\n' for r in reversed(rows)))
        second=base/'second';invoke('plan','--annotations',annotations,'--exclusions',excluded,'--output',second)
        assert json.loads((second/'manifest.json').read_text())['rows']==selected,'Ordering changed the prospective targets/splits'
        dev=[r for r in selected if r['split']=='development'];a,b=dev[:2]
        def proposals(shown,pair):
            return [dict(start=w[0],end=w[1],score=.99-i*.01,rank=i+1) for i,w in enumerate([shown,pair[0],pair[1]]+[shown]*7)]
        predictions=base/'predictions.json';prediction_rows=[dict(source_video_id=a['source_video_id'],vid=a['vid'],qid=a['qid'],candidates=proposals(a['intended_pair'][0],a['intended_pair'])),dict(source_video_id=b['source_video_id'],vid=b['vid'],qid=b['qid'],candidates=proposals([0.,20.],b['intended_pair']))];predictions.write_text(json.dumps(prediction_rows))
        unidentified=base/'unidentified.json';unidentified.write_text(json.dumps([{k:v for k,v in r.items() if k not in ['vid','qid']} for r in prediction_rows]));invoke('episodes','--prepared',second,'--predictions',unidentified,'--output',base/'unidentified-episodes',ok=False)
        for field,changed_value in [('qid',a['qid']^1),('vid',a['vid'].replace('_0.0_20.0','_20.0_40.0'))]:
            mismatch=base/f'wrong-{field}.json';mismatch.write_text(json.dumps([dict(prediction_rows[0],**{field:changed_value})]));invoke('episodes','--prepared',second,'--predictions',mismatch,'--output',base/f'wrong-{field}-episodes',ok=False)
        episodes=base/'episodes';invoke('episodes','--prepared',second,'--predictions',predictions,'--output',episodes)
        e=json.loads((episodes/'episodes.json').read_text());inputs=list(e['method_inputs'].values());labels=e['labels']
        assert len(inputs)==2 and len(labels)==2 and {r['response'] for r in inputs}=={'overlap','later'}
        assert {k:v for k,v in inputs[0].items() if k!='response'}=={k:v for k,v in inputs[1].items() if k!='response'},'Target leaked into paired inputs'
        assert all(set(r)=={'source_video_id','vid','qid','query','duration','shown','candidates','response'} for r in inputs)
        assert e['screening']['answers_coincide']==1 and e['screening']['missing_predictions']==278 and e['screening']['confirmation_not_inspected']==120
        assert {tuple(r['target']) for r in labels.values()}=={tuple(w) for w in a['intended_pair']}
        assert e['screening']['eligible_sources']==1 and e['screening']['candidate_sources']==400
        controls=base/'controls.json';perfect={name:{episode:dict(start=label['target'][0],end=label['target'][1],score=.9) for episode,label in labels.items()} for name in ['original','same_feedback_filter','frozen_crop']};controls.write_text(json.dumps(perfect));audited=base/'audit';invoke('audit','--episodes',episodes/'episodes.json','--controls',controls,'--output',audited)
        audit=json.loads((audited/'feasibility.json').read_text());assert audit['status']=='cheap_control_ceiling' and audit['relative_error_target'] is None and not audit['ready_for_fitting_protocol']
        assert audit['development_sources_with_strongest_control_error']==0 and audit['strongest_control_rate']==1.
        wrong={name:{episode:dict(start=0.,end=20.,score=.9) for episode in labels} for name in perfect};controls.write_text(json.dumps(wrong));audited_wrong=base/'audit-wrong';invoke('audit','--episodes',episodes/'episodes.json','--controls',controls,'--output',audited_wrong)
        audit=json.loads((audited_wrong/'feasibility.json').read_text());assert audit['status']=='insufficient_support' and not audit['ready_for_fitting_protocol'] and audit['relative_error_target']==.2
        assert audit['development_sources_with_strongest_control_error']==1 and audit['strongest_control_rate']==0.
        assert audit['controls']==wrong and audit['counts']['development']==1 and audit['counts']['train']==0
        # A different displayed prediction cannot redraw the precommitted pair.
        prediction_rows[0]['candidates']=proposals(a['intended_pair'][1],a['intended_pair']);predictions.write_text(json.dumps(prediction_rows));changed=base/'changed';invoke('episodes','--prepared',second,'--predictions',predictions,'--output',changed)
        assert json.loads((changed/'episodes.json').read_text())['labels']==labels
        # Neither confirmation predictions nor target-bearing method input are allowed.
        bad=base/'bad.json';confirmation=next(r for r in selected if r['split']=='confirmation');bad.write_text(json.dumps([dict(source_video_id=confirmation['source_video_id'],vid=confirmation['vid'],qid=confirmation['qid'],candidates=prediction_rows[0]['candidates'])]));rejected=invoke('episodes','--prepared',second,'--predictions',bad,'--output',base/'leaked-confirmation',ok=False);assert 'Confirmation outcomes remain closed' in rejected.stderr
        bad.write_text(json.dumps([dict(prediction_rows[0],target=a['intended_pair'][0])]));invoke('episodes','--prepared',second,'--predictions',bad,'--output',base/'leaked-target',ok=False)
        assert not (base/'leaked-confirmation').exists() and not (base/'leaked-target').exists()
        invoke('episodes','--prepared',second,'--predictions',predictions,'--output',episodes,ok=False)
        invoke('plan','--annotations',annotations,'--exclusions',excluded,'--output',first,ok=False)
        final=base/'highlight_val_release.jsonl';final.write_text(annotations.read_text());invoke('plan','--annotations',final,'--exclusions',excluded,'--output',base/'wrong-split',ok=False)
        # A source that loses annotation eligibility stays in its original pool/split.
        lost=selected[0]['source_video_id'];altered=[dict(r,relevant_windows=[[0.,2.]]) if r['vid'].rsplit('_',2)[0]==lost else r for r in rows];annotations.write_text(''.join(json.dumps(r)+'\n' for r in altered));without_pair=base/'without-pair';invoke('plan','--annotations',annotations,'--exclusions',excluded,'--output',without_pair);no_pair=json.loads((without_pair/'manifest.json').read_text())['rows']
        assert [r['source_video_id'] for r in no_pair]==ids and no_pair[0]['status']=='no_separated_pair' and 'intended_pair' not in no_pair[0]
        # Independent known-outcome source-paired fixture makes the support gate reachable.
        supported=dict(scope='video-intent-episodes-only',confirmation_outcomes_closed=True,labels={},method_inputs={},screening={'candidate_sources':400})
        for i in range(110):
            source=f'gate-source-{i}';split='train' if i<80 else 'development';shown=[8.,10.] if i%2 else [0.,2.]
            for j,target in enumerate([[0.,2.],[16.,18.]]):
                episode=f'{source}-intent-{j}';answer=('earlier' if j==0 and i%2 else 'overlap' if j==0 else 'later');supported['labels'][episode]=dict(source_video_id=source,split=split,target=target);supported['method_inputs'][episode]=dict(duration=20.,response=answer)
        supported_path=base/'supported.json';supported_path.write_text(json.dumps(supported));controls.write_text(json.dumps({name:{episode:dict(start=0.,end=20.,score=.8) for episode in supported['labels']} for name in perfect}));support_audit=base/'support-audit';invoke('audit','--episodes',supported_path,'--controls',controls,'--output',support_audit);support=json.loads((support_audit/'feasibility.json').read_text());assert support['ready_for_fitting_protocol'] and not support['fitting_activated'] and support['counts']=={'train':80,'development':30} and support['development_sources_with_strongest_control_error']==30
        assert all(support['development_response_counts'].values()) and support['relative_error_target']==.2
        return dict(status='passed',mode='synthetic_metadata_only',checks=['400unique source groups','all query/clip variants grouped','all prior planned source exclusion','200/80/120split before eligibility and predictions','canonical separated target pair','input-order invariance','TRAIN-only annotation name','exclusive output','pair fixed before prediction changes','answer-only paired input differences','no target/index/IoU in method input','no confirmation outcome access','equal-answer exclusion without redraw','all screening denominators retained','cheap-control ceiling stops learning','attainable relative-error target','support/category/headroom floors','all control intervals and scores retained','source draw before annotation eligibility','reachable support gate at80train/30development','isolated no-site-packages metadata execution','missing or wrong clip/query identity refused'],command='.venv/bin/python -B tests/e2e_intent_prepare.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))
