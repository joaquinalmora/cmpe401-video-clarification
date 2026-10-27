"""Explicitly synthetic CLI E2E; never reads production collections or answers."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from clarify_video.human_study import public_case

def run():
    with tempfile.TemporaryDirectory(prefix='human-v3-synthetic-') as tmp:
        folder=Path(tmp)
        rows=[]
        for i,(role,condition,action) in enumerate([('practice','practice_answer','answer'),('study','direct','answer'),('study','gap','ask'),('study','learned','ask'),('study','gap','ask'),('study','direct','answer')]):
            rows.append(dict(case_id=f'C{i}',qid=i,vid=f'synthetic{i}_0_30',source_video_id=f'synthetic{i}',role=role,condition=condition,action=action,query='Synthetic',duration=30,references=[[20,30]],choices=[dict(id='A',start=0,end=10),dict(id='B',start=20,end=30)],candidates=[dict(start=0,end=10),dict(start=20,end=30)]))
        payload=dict(schema_version=1,run_id='synthetic-only',revision='synthetic-fixed',cases=[public_case(r) for r in rows])
        records=[]
        for i,choice in enumerate(['A','A','B','neither']):
            records.append(dict(case_id=f'C{i}',role=rows[i]['role'],action=rows[i]['action'],started_at=f'2026-10-18T00:00:{i*10:02}Z',completed_at=f'2026-10-18T00:00:{i*10+9:02}Z',active_ms=1000*(i+1),resume_count=0,status='completed',choice=choice,clarity='clear'))
        records.append(dict(case_id='C4',role='study',action='ask',started_at='2026-10-18T00:00:40Z',active_ms=500,resume_count=0,status='started'))
        answers=dict(schema_version=1,run_id='synthetic-only',revision='synthetic-fixed',label_source='qa_synthetic',total_cases=6,completed_count=4,records=records)
        for name,value in [('payload',payload),('manifest',dict(run_id='synthetic-only',cases=[dict(r,relevant_windows=r['references']) for r in rows])),('collection',dict(rows=rows,failures=[],unattempted=[])),('answers',answers)]:
            (folder/(name+'.json')).write_text(json.dumps(value))
        original=(folder/'answers.json').read_bytes()
        base=[sys.executable,str(ROOT/'scripts/analyze_human_v3.py'),'--answers',str(folder/'answers.json'),'--payload',str(folder/'payload.json'),'--manifest',str(folder/'manifest.json'),'--collection',str(folder/'collection.json')]
        def invoke(output,*extra):
            return subprocess.run(base+['--output',str(folder/output),*extra],capture_output=True,text=True)
        assert invoke('qa-rejected.json').returncode!=0
        result=invoke('analysis.json','--synthetic-fixture')
        assert result.returncode==0,result.stderr
        assert (folder/'answers.json').read_bytes()==original
        report=json.loads((folder/'analysis.json').read_text())
        assert report['counts']==dict(completed_practice=1,completed_study=3,qa_records=5,partial_records=1,missing_records=1,collection_failures=0,collection_unattempted=0)
        gap=report['conditions']['gap']
        assert gap['accepted']==1 and gap['accepted_candidate_iou_mean']==1 and gap['original_top_iou_mean']==0
        assert gap['questions_shown_completed']==1 and gap['partial_questions_shown']==1 and gap['partial_active_ms']==500
        assert report['conditions']['learned']['none']==1 and report['conditions']['learned']['accepted_candidate_iou_mean'] is None
        assert report['conditions']['direct']['active_ms_total']==2000
        assert invoke('analysis.json','--synthetic-fixture').returncode!=0
        answers['revision']='wrong';(folder/'answers.json').write_text(json.dumps(answers))
        assert invoke('wrong.json','--synthetic-fixture').returncode!=0
        (folder/'answers.json').write_bytes(original)
        answers['revision']='synthetic-fixed';answers['records'][3]['choice']='unsure';(folder/'answers.json').write_text(json.dumps(answers))
        assert invoke('unsure.json','--synthetic-fixture').returncode==0
        assert json.loads((folder/'unsure.json').read_text())['conditions']['learned']['unsure']==1
        (folder/'answers.json').write_bytes(original)
        receipt={key:hashlib.sha256((folder/(name+'.json')).read_bytes()).hexdigest() for key,name in [('manifest_sha256','manifest'),('collection_sha256','collection'),('public_payload_sha256','payload')]}
        receipt['revision']=payload['revision'];(folder/'preparation.json').write_text(json.dumps(receipt))
        assert invoke('receipt-valid.json','--synthetic-fixture','--preparation',str(folder/'preparation.json')).returncode==0
        receipt['collection_sha256']='changed';(folder/'preparation.json').write_text(json.dumps(receipt))
        assert invoke('receipt-invalid.json','--synthetic-fixture','--preparation',str(folder/'preparation.json')).returncode!=0
        original_collection=(folder/'collection.json').read_bytes()
        bad_collection=json.loads(original_collection);bad_collection['rows'][2]['references']=[[0,10]]
        (folder/'collection.json').write_text(json.dumps(bad_collection))
        assert invoke('changed-reference.json','--synthetic-fixture').returncode!=0,'changed reference accepted'
        (folder/'collection.json').write_bytes(original_collection)
        for key in ['qid','vid','source_video_id','query','duration']:
            bad_collection=json.loads(original_collection);bad_collection['rows'][2][key]='changed'
            (folder/'collection.json').write_text(json.dumps(bad_collection))
            assert invoke('identity-'+key+'.json','--synthetic-fixture').returncode!=0,key
        (folder/'collection.json').write_bytes(original_collection)
        baseline=json.loads(original)
        mutations=[('run',lambda a:a.update(run_id='wrong')),('duplicate',lambda a:a['records'][2].update(case_id='C1')),('unoffered',lambda a:a['records'][1].update(choice='B')),('invalid-time',lambda a:a['records'][1].update(active_ms=900000)),('unsupported',lambda a:a['records'][1].update(oracle_choice='B'))]
        for name,mutate in mutations:
            bad=copy.deepcopy(baseline);mutate(bad);(folder/'answers.json').write_text(json.dumps(bad))
            assert invoke(name+'.json','--synthetic-fixture').returncode!=0,name
        (folder/'answers.json').write_bytes(original)
        assert (folder/'answers.json').read_bytes()==original
        return dict(status='passed',mode='qa_synthetic',checks=['QA rejected without explicit fixture mode','known accepted IoU and original top remain distinct','none and unsure never replaced by oracle','partial and missing accounting','existing output refused','wrong revision rejected','input bytes unchanged','wrong run and duplicate case rejected','unoffered locked choice rejected','invalid timing and unsupported fields rejected','practice excluded; recorded paused active time preserved','changed annotation rejected against original manifest','valid preparation accepted; changed receipt hash rejected'],e2e_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),provenance=report['provenance'],command='.venv/bin/python tests/e2e_human_v3_analysis.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as output:json.dump(result,output,indent=2);output.write('\n')
    print(json.dumps(result,indent=2))
