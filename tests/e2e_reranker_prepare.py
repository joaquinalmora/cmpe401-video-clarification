"""Relocated metadata-only preparation, with numerical/model imports denied."""
from datetime import datetime, timezone, timedelta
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


def run():
    with tempfile.TemporaryDirectory(prefix='reranker-metadata-') as tmp:
        base=Path(tmp);root=base/'video-clarification'
        for folder in ['scripts','src/clarify_video','docs','tests','.cache/features','reports/policy-oracle-v1','reports/policy-followup-v2']:
            (root/folder).mkdir(parents=True)
        for name in ['scripts/run_reranker_pilot.py','src/clarify_video/reranker_data.py','src/clarify_video/data.py','src/clarify_video/__init__.py','src/clarify_video/reranker.py','src/clarify_video/clip_fallback.py','src/clarify_video/metrics.py','src/clarify_video/interaction.py','src/clarify_video/review.py','docs/reranker-pilot-20261019.md','tests/e2e_reranker.py','tests/e2e_reranker_prepare.py']:
            if (ROOT/name).exists():shutil.copyfile(ROOT/name,root/name)
        rows=[]
        # These are deliberately not real NPY arrays: prepare must inspect only ZIP metadata.
        namespace={'__file__':str(ROOT/'src/clarify_video/data.py')};exec((ROOT/'src/clarify_video/data.py').read_text().split('def ')[0],namespace)
        for i in range(399):
            row=dict(source_video_id=f'synthetic-{i:03}',qid=i,vid=f'synthetic-{i:03}_0_4',query=f'Synthetic query {i}',duration=4.,video_sha256=f'{i:064x}',checkpoint_sha256='synthetic-checkpoint',split='train' if i<199 else 'dev',candidates=[dict(start=0.,end=2.,rank=j+1,score=1.-j/20) for j in range(10)],references=[[2.,4.]])
            rows.append(row)
            key=hashlib.sha256(json.dumps([row['video_sha256'],row['query'],namespace['CLIP_SHA'],namespace['SOURCE_REV'],'fps=.5;crop=224;normalize;max_text=32']).encode()).hexdigest()
            with zipfile.ZipFile(root/'.cache/features'/f'{key}.npz','w') as archive:
                archive.writestr('video.npy',b'not-an-array');archive.writestr('text.npy',b'not-an-array')
        (root/'reports/policy-oracle-v1/dataset.json').write_text(json.dumps(dict(rows=rows[:249],failures=[dict(reason='historical-unavailable')])) )
        (root/'reports/policy-followup-v2/dev.json').write_text(json.dumps(dict(rows=rows[249:],failures=[])))
        (root/'docs/reranker-pilot-20261019.md').write_text('Synthetic protocol for relocated E2E')
        blocker=base/'blocker';blocker.mkdir()
        (blocker/'sitecustomize.py').write_text("import sys\nclass Block:\n def find_spec(self, fullname, path=None, target=None):\n  if fullname.split('.')[0] in ('numpy','torch','scipy'):\n   raise RuntimeError('numerical/model import forbidden during prepare: '+fullname)\nsys.meta_path.insert(0,Block())\n")
        env=dict(os.environ,PYTHONPATH=str(blocker),PYTHONDONTWRITEBYTECODE='1')
        command=[sys.executable,'-B',str(root/'scripts/run_reranker_pilot.py'),'prepare','--output',str(root/'outputs/prepared')]
        done=subprocess.run(command,env=env,capture_output=True,text=True)
        assert done.returncode==0,done.stderr
        manifest=json.loads((root/'outputs/prepared/manifest.json').read_text())
        assert manifest['status']=='prepared_not_activated' and manifest['source_count']==399
        assert len(manifest['timing_sources'])==32 and len(set(manifest['timing_sources']))==32
        assert not any('references' in r or 'oracle' in r for r in manifest['rows'])
        assert manifest['activation_required'] and not (root/'outputs/prepared/activation.json').exists()
        assert len(manifest['outer_folds'])==399 and len(set(manifest['outer_folds'].values()))==4
        assert len(manifest['cache_sha256'])==399
        assert subprocess.run(command,env=env,capture_output=True).returncode!=0
        args=[sys.executable,'-B',str(root/'scripts/run_reranker_pilot.py'),'pilot','--prepared',str(root/'outputs/prepared')]
        refusal=subprocess.run(args,env=env,capture_output=True,text=True)
        assert refusal.returncode!=0 and 'activation' in refusal.stderr.lower()
        now=datetime.now(timezone.utc)
        authorization=dict(authorized=True,scope='video-reranker-feasibility-only',seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,ledger=str((root/'outputs/prepared/ledger').resolve()),manifest_sha256=hashlib.sha256((root/'outputs/prepared/manifest.json').read_bytes()).hexdigest(),authorized_at=now.isoformat(),expires_at=(now+timedelta(hours=1)).isoformat(),user_instruction='SYNTHETIC authorization test only; never launch real work')
        activation=root/'outputs/prepared/test-activation.json'
        activation.write_text(json.dumps(authorization))
        check=[sys.executable,'-B',str(root/'scripts/run_reranker_pilot.py'),'check-activation','--prepared',str(root/'outputs/prepared'),'--activation',str(activation)]
        valid=subprocess.run(check,env=env,capture_output=True,text=True)
        assert valid.returncode==0,valid.stderr
        assert not (root/'outputs/prepared/activation-consumed.json').exists()
        for key,value in [('authorized',False),('scope','scientific-cv'),('cpu_threads',4),('sampled_memory_bytes',6000000000),('seconds_cap',3600),('manifest_sha256','changed'),('ledger',str(root/'outputs/other')),('authorized_at',(now-timedelta(hours=2)).isoformat()),('expires_at',(now-timedelta(seconds=1)).isoformat())]:
            bad=dict(authorization);bad[key]=value;activation.write_text(json.dumps(bad))
            assert subprocess.run(check,env=env,capture_output=True).returncode!=0,key
        activation.write_text(json.dumps(authorization))
        (root/'outputs/prepared/activation-consumed.json').write_text('{}')
        assert subprocess.run(check,env=env,capture_output=True).returncode!=0
        (root/'outputs/prepared/activation-consumed.json').unlink()
        source=root/'src/clarify_video/reranker.py';original=source.read_bytes();source.write_bytes(original+b'\n# changed\n')
        assert subprocess.run(check,env=env,capture_output=True).returncode!=0
        source.write_bytes(original)
        changed=json.loads((root/'reports/policy-followup-v2/dev.json').read_text());changed['rows'][0]['source_video_id']=rows[0]['source_video_id']
        (root/'reports/policy-followup-v2/dev.json').write_text(json.dumps(changed))
        badcommand=command[:-1]+[str(root/'outputs/overlap')]
        assert subprocess.run(badcommand,env=env,capture_output=True).returncode!=0
        assert not (root/'outputs/overlap').exists()
        return dict(status='passed',mode='synthetic_metadata_only',checks=['399-source relocated preparation','invalid NPY bytes never decoded','numpy/torch/scipy imports blocked','deterministic 32-source timing sample and nested source folds','inference-only manifest contains no references/outcomes','all cache hashes frozen','no activation or job created','overwrite and source overlap refused','fresh activation validation without numerical imports','expired/wrong cap/scope/manifest/ledger/consumed/source-change activation refused'],command='.venv/bin/python -B tests/e2e_reranker_prepare.py',test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

if __name__=='__main__':
    report=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps(report,indent=2))
