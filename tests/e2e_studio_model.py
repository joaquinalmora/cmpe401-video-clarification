"""Synthetic process E2E for the bounded studio predictor worker.

Potential failures: privileged requests before heavy imports, foreign/changed
media, unbounded deadlines, wrong recovery coordinates and accidental model
imports in fixture mode. No released weights or real media are read here.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/video_studio_model.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    media=output/'synthetic.mp4'
    generate=['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','color=c=blue:s=64x64:r=2:d=12','-an','-c:v','libx264','-threads','1','-filter_threads','1','-filter_complex_threads','1','-y',str(media)]
    r=subprocess.run(generate,capture_output=True,text=True,timeout=20);(output/'generate.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    request=dict(backend='synthetic',operation='initial',query='synthetic object',duration=12.,media_path=str(media),video_sha256=hashlib.sha256(media.read_bytes()).hexdigest(),checkpoint_sha256='b'*64,region=[0.,12.],cache_directory=str(output/'cache'),fixture_scenario='normal',fixture_delay=.2)
    def call(name,value,valid=True,stop=None):
        path=output/(name+'-request.json');path.write_text(json.dumps(value,allow_nan=False)+'\n');destination=output/name
        cmd=[sys.executable,'-B',str(CLI),'--request',str(path),'--output',str(destination),'--stop-at',str(stop or time.time()+15)]
        r=subprocess.run(cmd,capture_output=True,text=True,timeout=20,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2'))
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        if not valid:
            assert not (destination/'result.json').exists();return r
        return json.loads((destination/'result.json').read_text())
    initial=call('initial',request)
    assert initial['status']=='complete' and initial['real_model_calls']==0 and initial['resources']['synthetic_fixture']
    p=initial['prediction'];assert len(p['candidates'])==10 and all(c['start']==4 and c['end']==6 for c in p['candidates'])
    assert set(p)=={'query','duration','video_sha256','checkpoint_sha256','backend','region','candidates'}
    recovery=call('recovery',request|dict(operation='recovery',region=[6.,12.]))
    assert recovery['prediction']['candidates']==[dict(start=8.,end=10.,score=.9)]
    assert initial['resources']['forbidden_model_imports_loaded']==[]
    checks.append('12second hashed fixture gives ten initial overlaps and absolute8..10 recovery without model imports')
    centered=call('centered',request|dict(operation='recovery',region=[0.,4.]))
    assert centered['prediction']['candidates']==[dict(start=1.,end=3.,score=.9)]
    empty=call('empty',request|dict(operation='recovery',region=[6.,12.],fixture_scenario='empty'))
    assert empty['prediction']['candidates']==[]
    call('empty-initial',request|dict(fixture_scenario='empty'),valid=False)
    call('failure',request|dict(fixture_scenario='failure'),valid=False)
    call('deadline',request|dict(fixture_scenario='slow',fixture_delay=.5),valid=False,stop=time.time()+.1)
    delayed=call('slow',request|dict(fixture_scenario='slow',fixture_delay=.1))
    assert delayed['resources']['total_seconds']>=.1
    checks.append('absolute centered ROI, empty recovery, named failure and bounded slow/deadline fixtures')
    for name,value in [('bad-hash',request|dict(video_sha256='c'*64)),('privileged',request|dict(target=[8,10])),('invalid-region',request|dict(region=[1.,12.])),('foreign-media',request|dict(media_path='/tmp/foreign-unopened.mp4')),('foreign-cache',request|dict(cache_directory='/tmp/foreign-cache'))]:
        call(name,value,valid=False)
    denied=call('confidential',request|dict(media_path=str(output/'Confidential'/'unopened.mp4')),valid=False)
    assert 'Confidential lexical path forbidden' in denied.stderr
    assert not (output/'Confidential').exists()
    checks.append('source hashes, privileged fields, initial ROI, foreign paths and lexical Confidential refuse')
    # Existing supervisor stage directories are allowed, but results cannot overwrite.
    stage=output/'supervised';stage.mkdir();(stage/'config.json').write_text('{}')
    supervised=call('supervised',request)
    assert (stage/'config.json').read_text()=='{}' and supervised['status']=='complete'
    before=hashlib.sha256((output/'initial/result.json').read_bytes()).hexdigest()
    rerun=subprocess.run([sys.executable,'-B',str(CLI),'--request',str(output/'initial-request.json'),'--output',str(output/'initial')],capture_output=True,text=True,timeout=10)
    assert rerun.returncode and hashlib.sha256((output/'initial/result.json').read_bytes()).hexdigest()==before
    checks.append('precreated supervisor directories work and fresh result writes preserve old output')
    probe=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--probe-geometry','--output',str(output/'geometry-proof.json')],capture_output=True,text=True,timeout=10)
    (output/'geometry-proof.log').write_text(probe.stdout+probe.stderr)
    assert probe.returncode==0,probe.stdout+probe.stderr
    assert json.loads((output/'geometry-proof.json').read_text())['status']=='passed'
    checks.append('crop-relative start/end seconds map by offset and strict ROI clipping, not center/width')
    result=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,real_model_calls=0,real_media_access=False)
    (output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n');return result


def probe_geometry(output):
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video.studio_model import _global_candidates
    request=dict(region=[6.,12.],duration=12.)
    result=_global_candidates(request,[[2.,4.,.9],[-2.,1.,.8],[5.,9.,.7],[7.,8.,.6]])
    assert result==[dict(start=8.,end=10.,score=.9),dict(start=6.,end=7.,score=.8),dict(start=11.,end=12.,score=.7)]
    assert not any(n in sys.modules for n in ['torch','numpy'])
    import clarify_video.studio_model as model
    def deny_heavy(event,args):
        if event=='import' and args[0].split('.')[0] in ['torch','numpy']:raise AssertionError('Heavy import occurred before request validation')
        if event=='open' and isinstance(args[0],str) and ('model_best.ckpt' in args[0] or 'ViT-B-32.pt' in args[0]):raise AssertionError('Model asset read before request validation')
    sys.addaudithook(deny_heavy)
    try:model.run_request({'backend':'moment_detr','target':[1,2]},output.parent/'never-created',time.time()+5)
    except ValueError as error:assert 'Exact target-free predictor request' in str(error)
    else:raise AssertionError('Privileged real request was accepted')
    assert not (output.parent/'never-created').exists()
    output.write_text(json.dumps(dict(status='passed',coordinate_system='crop-relative start/end seconds'))+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe-geometry',action='store_true')
    args=p.parse_args()
    if args.probe_geometry:probe_geometry(args.output.resolve())
    else:print(json.dumps(run(args.output.resolve()),indent=2))
