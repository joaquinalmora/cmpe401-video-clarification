"""Process E2E: generated fixture media only, no original data or model access.

Failures considered: fractional overhang and true shortfall, timing/rate/origin
mismatch, changed normalization/media/source, partial success, timeout and parent
death leaving encoder children, reactivation, and wrong derivative provenance.
"""
import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/prepare_studio_media.py'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2)+'\n')


def fixture(output):
    output.mkdir(parents=True);templates={}
    for name,frames,fps in [('identity',60,30),('overhang',11,5),('padding',68,25)]:
        path=output/(name+'.mp4')
        r=subprocess.run(['ffmpeg','-v','error','-threads','1','-filter_threads','1','-f','lavfi','-i',("color=black:size=64x48:rate=25,drawbox=color=white:t=fill:enable='gte(t,1)'" if name=='padding' else f'testsrc2=size=64x48:rate={fps}'),'-frames:v',str(frames),'-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p','-bf','2','-threads','1',str(path)],capture_output=True,text=True,timeout=15)
        assert r.returncode==0,r.stderr;templates[name]=path
    rows=[];inputs={}
    for index in range(70):
        kind='identity' if index<29 else 'overhang' if index<67 else 'padding';path=templates[kind];source=f'generated{index:03}'
        rows.append(dict(source_video_id=source,vid=source+'_0_4',qid=index,query='Generated moving pattern only',duration=4. if kind=='padding' else 2.,case_index=index,media_path=str(path),media_sha256=sha(path),media_bytes=path.stat().st_size,prediction_path=str(output/f'prediction-{index}.json'),prediction_sha256='a'*64))
        inputs[str(path)]=sha(path)
    normalized=output/'normalization/manifest.json';write(normalized,dict(status='complete',scope='fixed-fit70-media-provenance-v1',synthetic=True,rows=rows,input_sha256=inputs,annotation_targets_read=False,quality_scoring=False,no_redraw=True,model_calls=0))
    write(normalized.with_name('manifest-freeze.json'),dict(sha256=sha(normalized)));return normalized,templates


def run(output):
    output.mkdir(parents=True,exist_ok=False);normalized,templates=fixture(output/'fixture');checks=[]
    def command(name,args,valid=True,timeout=90):
        r=subprocess.run([sys.executable,'-B',str(CLI),*map(str,args)],capture_output=True,text=True,timeout=timeout,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2'))
        (output/(name+'.log')).write_text(r.stdout+r.stderr);assert (r.returncode==0)==valid,r.stdout+r.stderr
        return json.loads(r.stdout) if valid else r
    prepared=output/'prepared'
    plan=command('prepare',['prepare','--normalized',normalized,'--output',prepared,'--synthetic'])
    assert plan['status']=='prepared' and plan['classified'] is False and not (prepared/'transform-plan.json').exists()
    before={str(path):sha(path) for path in templates.values()}
    result=command('execute',['execute','--prepared',prepared,'--instruction','Synthetic fixture preparation only; no original data/models','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()])
    assert result['status']=='complete'
    verified=command('verify',['verify','--prepared',prepared]);assert verified['status']=='verified'
    manifest=json.loads((prepared/'manifest.json').read_text());assert len(manifest['rows'])==70 and manifest['class_counts']==dict(identity=29,overhang=38,padding=3)
    assert before=={str(path):sha(path) for path in templates.values()}
    for row in manifest['rows']:
        assert row['media_sha256']==sha(Path(row['media_path']))
        if row['transform']=='identity':assert row['media_path']==row['original_media_path'] and row['media_sha256']==row['original_media_sha256']
        else:
            assert row['post_summary']['frames']==30*row['duration'] and row['post_summary']['fps']=='30' and row['media_path']!=row['original_media_path']
            assert row['post_presentation']['packet_count']==30*row['duration'] and row['post_presentation']['unique_pts'] is True
    assert json.loads((prepared/'transform-plan.json').read_text())['class_counts']==dict(identity=29,overhang=38,padding=3)
    checks.append('full70 generated clips preserve29identities and produce38overhang/3padding derivatives with exact30fps endpoints and unchanged originals')
    padding=manifest['rows'][67];means=[]
    for position in ['0.8','1.2','3.5']:
        sample=subprocess.run(['ffmpeg','-v','error','-threads','1','-ss',position,'-i',padding['media_path'],'-frames:v','1','-vf','format=gray','-f','rawvideo','-'],capture_output=True,timeout=10)
        assert sample.returncode==0 and len(sample.stdout)==64*48,sample.stderr
        means.append(sum(sample.stdout)/len(sample.stdout))
    write(output/'marker-samples.json',dict(times=[.8,1.2,3.5],mean_luminance=means))
    assert means[0]<30 and means[1]>220 and means[2]>220
    assert all(next(s for s in row['post_metadata']['streams'] if s['codec_type']=='video')['has_b_frames']>0 for row in manifest['rows'] if row['transform']!='identity')
    checks.append('B-frame packet presentation times retain k/30 endpoints and black-to-white marker remains at1second while only terminal frame pads the tail')
    command('consumed',['execute','--prepared',prepared,'--instruction','No retry','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()],False)
    checks.append('consumed successful preparation cannot reactivate or retry')
    original_normalized=normalized.read_bytes();normalization=json.loads(original_normalized)
    def variant(name,change):
        candidate=json.loads(original_normalized);change(candidate);path=output/'variants'/name/'manifest.json';write(path,candidate);write(path.with_name('manifest-freeze.json'),dict(sha256=sha(path)));return path
    bad=variant('unsupported',lambda m:m['rows'][0].update(duration=6.))
    rejected=output/'unsupported';command('unsupported-prepare',['prepare','--normalized',bad,'--output',rejected,'--synthetic'])
    command('unsupported-execute',['execute','--prepared',rejected,'--instruction','Synthetic unsupported extent','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()],False)
    dispositions=json.loads((rejected/'dispositions.json').read_text())
    assert len(dispositions)==70 and dispositions[0]['status']=='failed' and all(r['status']=='not_attempted' for r in dispositions[1:]) and not (rejected/'transform-plan.json').exists() and not (rejected/'manifest.json').exists()
    checks.append('unsupported first source fails before any encoder or complete transform lock, retaining all70 failed/unattempted dispositions')
    special={}
    for name,options in [('origin',['-c','copy','-output_ts_offset','0.25']),('vfr',['-vf',"select='not(mod(n,2))+not(mod(n,5))'",'-fps_mode','vfr','-c:v','libx264','-threads','1'])]:
        target=output/'fixture'/(name+'.mp4')
        generated=subprocess.run(['ffmpeg','-v','error','-threads','1','-i',str(templates['identity']),*options,str(target)],capture_output=True,text=True,timeout=15);assert generated.returncode==0,generated.stderr
        def replace(m,target=target):
            m['rows'][0].update(media_path=str(target),media_sha256=sha(target),media_bytes=target.stat().st_size);m['input_sha256'][str(target)]=sha(target)
        bad=variant(name,replace);rejected=output/name;command(name+'-prepare',['prepare','--normalized',bad,'--output',rejected,'--synthetic'])
        command(name+'-execute',['execute','--prepared',rejected,'--instruction','Synthetic invalid metadata','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()],False)
        assert not (rejected/'manifest.json').exists() and json.loads((rejected/'dispositions.json').read_text())[0]['status']=='failed'
    checks.append('actual generated nonzero-origin and variable-rate media are rejected inside owned classification without fallback')
    normalized.write_bytes(original_normalized+b' ')
    command('normalization-tamper',['prepare','--normalized',normalized,'--output',output/'bad-normalization','--synthetic'],False)
    normalized.write_bytes(original_normalized)
    source=templates['identity'];source_bytes=source.read_bytes();source.write_bytes(source_bytes+b'changed')
    command('media-tamper',['prepare','--normalized',normalized,'--output',output/'bad-media','--synthetic'],False);source.write_bytes(source_bytes)
    command('confidential',['prepare','--normalized',output/'Confidential/unopened.json','--output',output/'forbidden','--synthetic'],False)
    command('live-no-QA',['prepare','--normalized',output/'missing-original-manifest.json','--output',output/'no-QA'],False)
    assert not (output/'bad-normalization').exists() and not (output/'bad-media').exists() and not (output/'forbidden').exists() and not (output/'no-QA').exists()
    checks.append('normalization/media hash tampering, Confidential paths and live preparation without currentQA refuse before activation')
    disposition_path=prepared/'dispositions.json';saved=disposition_path.read_bytes();disposition_path.write_bytes(saved+b' ')
    command('disposition-tamper',['verify','--prepared',prepared],False);disposition_path.write_bytes(saved)
    config=prepared/'stage/config.json';saved=config.read_bytes();config.write_bytes(saved+b' ')
    command('config-tamper',['verify','--prepared',prepared],False);config.write_bytes(saved)
    candidate=prepared/'stage/result.json';saved=candidate.read_bytes();candidate.write_bytes(saved+b' ')
    command('result-tamper',['verify','--prepared',prepared],False);candidate.write_bytes(saved)
    derivative=Path(manifest['rows'][29]['media_path']);saved=derivative.read_bytes();derivative.write_bytes(saved+b' ')
    command('derivative-tamper',['verify','--prepared',prepared],False);derivative.write_bytes(saved)
    checks.append('config/control/launch, sealed candidate result and derivative-byte tampering invalidate closed verification')
    badsource=output/'source-guard';command('source-prepare',['prepare','--normalized',normalized,'--output',badsource,'--synthetic']);p=json.loads((badsource/'plan.json').read_text());p['source_sha256'][str(CLI)]='0'*64;write(badsource/'plan.json',p);write(badsource/'plan-freeze.json',dict(sha256=sha(badsource/'plan.json')))
    command('source-execute',['execute','--prepared',badsource,'--instruction','Synthetic source mismatch','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()],False);assert not (badsource/'activation-consumed.json').exists()
    checks.append('a frozen plan with changed source binding refuses before consuming activation')
    timed=output/'timeout';command('timeout-prepare',['prepare','--normalized',normalized,'--output',timed,'--synthetic'])
    command('timeout-execute',['execute','--prepared',timed,'--instruction','Synthetic reduced timeout only','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),'--fixture-seconds','.5'],False)
    control=json.loads((timed/'stage/control.json').read_text());assert control['status']=='failed' and control['cleanup']['clean'] and not control['cleanup']['remaining_pids'] and not (timed/'manifest.json').exists()
    assert len(json.loads((timed/'dispositions.json').read_text()))==70
    checks.append('reduced synthetic deadline stops owned worker/tools, keeps failed ledger and70dispositions, and publishes no canonical manifest')
    orphan=output/'parent-death';command('parent-prepare',['prepare','--normalized',normalized,'--output',orphan,'--synthetic'])
    import psutil
    with (output/'parent-death.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-B',str(CLI),'execute','--prepared',str(orphan),'--instruction','Synthetic parent-death cleanup only','--hard-stop-at',(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()],stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+15
        while not (orphan/'stage/worker-started.json').exists():
            assert process.poll() is None,'Parent ended before worker fixture';assert time.monotonic()<deadline;time.sleep(.01)
        worker=json.loads((orphan/'stage/worker-started.json').read_text())['worker'];ids=json.loads((orphan/'stage/owned-processes.json').read_text());ids.append(worker)
        sys.path.insert(0,str(ROOT/'src'))
        from clarify_video import scoped_supervision
        try:ids.extend(scoped_supervision.child_identities(worker))
        finally:
            if process.poll() is None:process.kill()
            process.wait(timeout=5)
        def alive(item):
            try:current=psutil.Process(item['pid']);return abs(current.create_time()-item['created'])<.01 and current.is_running() and current.status()!=psutil.STATUS_ZOMBIE
            except psutil.NoSuchProcess:return False
        while any(alive(item) for item in ids):
            assert time.monotonic()<deadline,'Owned process survived parent death';time.sleep(.05)
    write(output/'parent-death-identities.json',dict(ended=ids,remaining=0))
    assert not (orphan/'manifest.json').exists() and len(json.loads((orphan/'dispositions.json').read_text()))==70
    command('parent-verify',['verify','--prepared',orphan],False)
    checks.append('killed controller causes worker and observed owned descendants to end without a complete manifest or reusable activation')
    manifest_path=prepared/'manifest.json';manifest_original=manifest_path.read_bytes();freeze_path=prepared/'manifest-freeze.json';freeze_original=freeze_path.read_bytes()
    for field in ['synthetic','tools','annotation_targets_read','quality_scoring','no_redraw','model_calls']:
        altered=json.loads(manifest_original)
        if field=='tools':altered['tools']['ffmpeg']['version']+=' modified'
        elif field=='model_calls':altered[field]=1
        else:altered[field]=not altered[field]
        write(manifest_path,altered);write(freeze_path,dict(sha256=sha(manifest_path)))
        try:command('semantic-'+field,['verify','--prepared',prepared],False)
        finally:manifest_path.write_bytes(manifest_original);freeze_path.write_bytes(freeze_original)
    checks.append('edited and refrozen synthetic/tool/no-target/no-quality/no-redraw/model-call claims must equal the frozen plan and fixed contract')
    command('final-verify',['verify','--prepared',prepared])
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location('media_for_test',CLI);module=module_from_spec(spec);spec.loader.exec_module(module)
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_model_calls=0,source_sha256=module.sources(),canonical_path=str(prepared),normalization_path=str(normalized))
    write(output/'receipt.json',receipt);return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
