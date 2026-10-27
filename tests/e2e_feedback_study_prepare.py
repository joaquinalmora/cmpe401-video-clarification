"""Scientific metadata CLI freeze and activation refusals, without model imports."""
from datetime import datetime,timezone,timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def run():
    from clarify_video.feedback_study_control import FILES
    from clarify_video.feedback_pilot_control import SOURCE_FILES
    with tempfile.TemporaryDirectory(prefix='feedback-scientific-meta-') as tmp:
        tmp=Path(tmp);root=tmp/'course/video-clarification';root.mkdir(parents=True)
        for name in set(FILES)|set(SOURCE_FILES):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,path)
        rows=[];hashes={}
        for i in range(399):
            path=root/f'.cache/{i}.npz';path.parent.mkdir(exist_ok=True);path.write_bytes(b'not-an-array')
            hashes[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append(dict(source_video_id=f'synthetic-{i:03}',cache_path=str(path)))
        original=root/'outputs/old/manifest.json';original.parent.mkdir(parents=True)
        original.write_text(json.dumps(dict(source_count=399,rows=rows,cache_sha256=hashes,source_sha256={},input_sha256={})))
        pilot=root/'outputs/pilot';pilot.mkdir()
        (pilot/'manifest.json').write_text(json.dumps(dict(baseline_checkpoint='fake-checkpoint',baseline_checkpoint_expected_sha256='0'*64,source_sha256={},input_sha256={})))
        (pilot/'pilot-ending.json').write_text(json.dumps(dict(timing_complete=True,control=dict(status='complete'),worker_result=dict(synthetic_updates=315,real_cache_cases=8))))
        blocker=tmp/'blocker';blocker.mkdir();(blocker/'sitecustomize.py').write_text("import sys\nclass Block:\n def find_spec(self, fullname, path=None, target=None):\n  if fullname.split('.')[0] in ('torch','numpy','scipy'):raise RuntimeError('No numerical imports in metadata')\nsys.meta_path.insert(0,Block())\n")
        env=dict(os.environ,PYTHONPATH=str(blocker),PYTHONDONTWRITEBYTECODE='1');prepared=root/'outputs/study'
        now=datetime.now(timezone.utc);deadline=(now+timedelta(minutes=30)).isoformat()
        command=[sys.executable,'-B',str(root/'scripts/run_feedback_study.py'),'prepare','--pilot',str(pilot),'--original-manifest',str(original),'--output',str(prepared),'--hard-stop',deadline]
        done=subprocess.run(command,env=env,capture_output=True,text=True);assert done.returncode==0,done.stderr
        m=json.loads((prepared/'manifest.json').read_text());assert len(m['rows'])==399
        assert sum(r['split']=='train' for r in m['rows'])==299 and sum(r['split']=='dev' for r in m['rows'])==100
        assert not (prepared/'ledger').exists() and not (prepared/'activation-consumed.json').exists()
        assert subprocess.run(command,env=env,capture_output=True).returncode!=0
        request=dict(authorized=True,scope='video-feedback-cached-scientific',authorized_at=now.isoformat(),expires_at=deadline,hard_stop_at=deadline,manifest_sha256=hashlib.sha256((prepared/'manifest.json').read_bytes()).hexdigest(),seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,ledger=str(prepared.resolve()/'ledger'),user_instruction='Synthetic activation')
        activation=prepared/'test.json';activation.write_text(json.dumps(request))
        check=[sys.executable,'-B',str(root/'scripts/run_feedback_study.py'),'check-activation','--prepared',str(prepared),'--activation',str(activation)]
        done=subprocess.run(check,env=env,capture_output=True,text=True);assert done.returncode==0,done.stderr
        for key,value in [('scope','video-feedback-timing-only'),('seconds_cap',7200),('cpu_threads',4),('sampled_memory_bytes',6000000000),('manifest_sha256','wrong'),('hard_stop_at',(now+timedelta(days=1)).isoformat()),('expires_at',(now-timedelta(seconds=1)).isoformat())]:
            wrong=dict(request);wrong[key]=value;activation.write_text(json.dumps(wrong));assert subprocess.run(check,env=env,capture_output=True).returncode!=0,key
        activation.write_text(json.dumps(request));(prepared/'activation-consumed.json').write_text('{}')
        assert subprocess.run(check,env=env,capture_output=True).returncode!=0
        return dict(status='passed',mode='relocated_synthetic_metadata_only',checks=['scientific freeze without numerical imports or array decoding','399 distinct sources split299/100 before fitting','new output and pilot pass required','wrong scope/resource/hash/deadline and consumed activation refused'],command='.venv/bin/python -B tests/e2e_feedback_study_prepare.py')


if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(result,indent=2))
