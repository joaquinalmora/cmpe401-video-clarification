"""Relocated metadata/activation E2E, refusing all numerical/model imports."""
from datetime import datetime,timezone,timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))

def run():
    from clarify_video.feedback_pilot_control import SOURCE_FILES
    with tempfile.TemporaryDirectory(prefix='feedback-prep-synthetic-') as tmp:
        base=Path(tmp);root=base/'course/video-clarification';root.mkdir(parents=True)
        for name in SOURCE_FILES:
            dst=root/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,dst)
        rows=[];hashes={}
        for i in range(399):
            cache=root/f'.cache/features/{i}.npz';cache.parent.mkdir(parents=True,exist_ok=True)
            with zipfile.ZipFile(cache,'w') as archive:
                archive.writestr('video.npy',b'not-array');archive.writestr('text.npy',b'not-array')
            hashes[str(cache)]=hashlib.sha256(cache.read_bytes()).hexdigest()
            rows.append(dict(source_video_id=f'synthetic-{i:03}',cache_path=str(cache),checkpoint_sha256='0'*64,duration=12.,qid=i,query='Synthetic',candidates=[dict(start=4.,end=8.,score=.9,rank=1)]))
        original=base/'original.json';original.write_text(json.dumps(dict(source_count=399,rows=rows,cache_sha256=hashes,source_sha256={},input_sha256={})))
        checkpoint=root/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt';checkpoint.parent.mkdir(parents=True);checkpoint.write_bytes(b'not-a-model')
        blocker=base/'blocker';blocker.mkdir();(blocker/'sitecustomize.py').write_text("import sys\nclass Block:\n def find_spec(self, fullname, path=None, target=None):\n  if fullname.split('.')[0] in ('numpy','torch','scipy'): raise RuntimeError('Numerical import forbidden')\nsys.meta_path.insert(0,Block())\n")
        env=dict(os.environ,PYTHONPATH=str(blocker),PYTHONDONTWRITEBYTECODE='1')
        prepared=root/'outputs/prepared'
        command=[sys.executable,'-B',str(root/'scripts/run_feedback_pilot.py'),'prepare','--original-manifest',str(original),'--output',str(prepared)]
        done=subprocess.run(command,env=env,capture_output=True,text=True);assert done.returncode==0,done.stderr
        m=json.loads((prepared/'manifest.json').read_text());assert m['status']=='prepared_not_activated' and len(m['rows'])==8
        assert not any('references' in row or 'targets' in row for row in m['rows'])
        assert not (prepared/'activation.json').exists() and not (prepared/'ledger').exists()
        assert subprocess.run(command,env=env,capture_output=True).returncode!=0
        now=datetime.now(timezone.utc);request=dict(authorized=True,scope='video-feedback-timing-only',manifest_sha256=hashlib.sha256((prepared/'manifest.json').read_bytes()).hexdigest(),authorized_at=now.isoformat(),expires_at=(now+timedelta(minutes=30)).isoformat(),hard_stop_at=(now+timedelta(minutes=30)).isoformat(),seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,ledger=str((prepared/'ledger').resolve()),user_instruction='Synthetic test authorization only')
        activation=prepared/'test-activation.json';activation.write_text(json.dumps(request))
        check=[sys.executable,'-B',str(root/'scripts/run_feedback_pilot.py'),'check-activation','--prepared',str(prepared),'--activation',str(activation)]
        done=subprocess.run(check,env=env,capture_output=True,text=True);assert done.returncode==0,done.stderr
        for key,value in [('authorized',False),('scope','scientific-training'),('seconds_cap',3600),('cpu_threads',4),('sampled_memory_bytes',6000000000),('manifest_sha256','changed'),('expires_at',(now-timedelta(seconds=1)).isoformat()),('hard_stop_at',(now+timedelta(hours=2)).isoformat())]:
            changed=dict(request);changed[key]=value;activation.write_text(json.dumps(changed));assert subprocess.run(check,env=env,capture_output=True).returncode!=0,key
        activation.write_text(json.dumps(request));(prepared/'activation-consumed.json').write_text('{}');assert subprocess.run(check,env=env,capture_output=True).returncode!=0
        return dict(status='passed',mode='synthetic_metadata_only',checks=['relocated setup with numerical/model imports denied','invalid array/checkpoint bytes never loaded','eight fixed sources and no reference targets in manifest','no activation or ledger created','overwrite and wrong/stale/consumed activation refused','CPU/RAM/deadline/hash scope binding'],command='.venv/bin/python -B tests/e2e_feedback_prepare.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(result,indent=2))
