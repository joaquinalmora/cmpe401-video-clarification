"""Actual generated-media timing/provenance check, without models or labels."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    source = output / 'generated-300.mp4'
    generated = ['ffmpeg','-v','error','-nostdin','-f','lavfi','-i',
                 'color=black:s=320x180:r=2:d=300','-vf',
                 "drawbox=x=0:y=0:w=iw:h=ih:color=white:t=fill:enable='gte(t,149)*lt(t,151)'",
                 '-an','-c:v','libx264','-threads','1','-filter_threads','1',
                 '-pix_fmt','yuv420p','-movflags','+faststart',str(source)]
    subprocess.run(generated, check=True, capture_output=True, timeout=30)
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    request = dict(source_id='generated-media-300', video_sha256=source_hash, duration=300,
                   query='Generated bright transition', checkpoint_sha256='b'*64,
                   method='coarse', call_budget=2)
    request['coarse_index'] = dict(scope='long-video-coarse-relevance-v1',source_id=request['source_id'],
        video_sha256=source_hash,duration=300,query_sha256=hashlib.sha256(request['query'].encode()).hexdigest(),
        encoder_sha256='c'*64,recipe='window150-stride120-v1',
        entries=[dict(window_id=i,relevance=x) for i,x in enumerate([.2,.9,.8])])
    inputs=output/'request.json'; inputs.write_text(json.dumps(request)+'\n')
    plan=output/'plan.json'
    subprocess.run([sys.executable,'-I','-B',str(ROOT/'scripts/long_video.py'),'plan','--input',str(inputs),'--output',str(plan)],check=True,capture_output=True,timeout=15)
    destination=output/'prepared'
    command=[sys.executable,'-I','-B',str(ROOT/'scripts/prepare_long_video_media.py'),
             '--plan',str(plan),'--source',str(source),'--output',str(destination)]
    result=subprocess.run(command,capture_output=True,text=True,timeout=100,
                          env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1'})
    (output/'prepare.log').write_text(result.stdout+result.stderr)
    assert result.returncode==0,result.stdout+result.stderr
    manifest=json.loads((destination/'manifest.json').read_text())
    assert manifest['status']=='complete' and manifest['real_model_calls']==0
    assert [(w['window_id'],w['region'],w['decoded_duration']) for w in manifest['windows']] == [(1,[120,270],150),(2,[240,300],60)]
    assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
    first=Path(manifest['windows'][0]['path'])
    levels=[]
    for second in [28.5,29.5,31.1,31.5]:
        image=subprocess.run(['ffmpeg','-v','error','-nostdin','-threads','1','-ss',str(second),'-i',str(first),
                              '-frames:v','1','-vf','scale=1:1','-filter_threads','1','-pix_fmt','gray','-f','rawvideo','pipe:1'],capture_output=True,check=True,timeout=10).stdout
        assert len(image)==1
        levels.append(image[0])
    assert levels[0]<20 and levels[1]>230 and levels[2]<20 and levels[3]<20,levels
    before=(destination/'manifest.json').read_bytes()
    repeated=subprocess.run(command,capture_output=True,text=True,timeout=15)
    assert repeated.returncode!=0 and (destination/'manifest.json').read_bytes()==before
    wrong=output/'wrong-plan.json';changed=json.loads(plan.read_text());changed['input']['video_sha256']='f'*64
    wrong.write_text(json.dumps(changed))
    refused=subprocess.run([sys.executable,'-I','-B',str(ROOT/'scripts/prepare_long_video_media.py'),
        '--plan',str(wrong),'--source',str(source),'--output',str(output/'refused')],capture_output=True,text=True,timeout=15)
    assert refused.returncode!=0 and not (output/'refused').exists()
    duplicated=output/'duplicate-plan.json'
    duplicated.write_text(plan.read_text().replace('"scope": "long-video-coordinator-v1"',
        '"scope": "invalid", "scope": "long-video-coordinator-v1"',1))
    denied=subprocess.run([sys.executable,'-I','-B',str(ROOT/'scripts/prepare_long_video_media.py'),
        '--plan',str(duplicated),'--source',str(source),'--output',str(output/'duplicate-refused')],capture_output=True,text=True,timeout=15)
    assert denied.returncode!=0 and not (output/'duplicate-refused').exists(), 'Ambiguous duplicate-field plan accepted'
    fakebin=output/'fakebin';fakebin.mkdir()
    fake=fakebin/'ffmpeg'
    fake.write_text('#!'+sys.executable+'\nraise SystemExit(9)\n');fake.chmod(0o700)
    failed=output/'encoding-failed'
    failed_command=[sys.executable,'-I','-B',str(ROOT/'scripts/prepare_long_video_media.py'),
        '--plan',str(plan),'--source',str(source),'--output',str(failed)]
    controlled_env=os.environ|{'PATH':str(fakebin)+os.pathsep+os.environ['PATH']}
    failure=subprocess.run(failed_command,capture_output=True,text=True,timeout=15,env=controlled_env)
    assert failure.returncode!=0
    dispositions=json.loads((failed/'manifest.json').read_text())
    assert dispositions['status']=='failed' and [w['status'] for w in dispositions['windows']]==['failed','not_attempted']
    fake.write_text('#!'+sys.executable+'\nimport time\ntime.sleep(30)\n')
    timeout=output/'encoding-timeout'
    timeout_command=failed_command[:-1]+[str(timeout),'--seconds-cap','1']
    timed=subprocess.run(timeout_command,capture_output=True,text=True,timeout=10,env=controlled_env)
    assert timed.returncode!=0
    dispositions=json.loads((timeout/'manifest.json').read_text())
    assert dispositions['status']=='failed' and dispositions['error']['type']=='TimeoutExpired'
    assert [w['status'] for w in dispositions['windows']]==['failed','not_attempted']
    receipt=dict(status='passed',checks=['Actual300s source yields exact150s/60s selected windows with preserved source bytes',
        'Global149–151s transition appears at local29–31s; sampled dark/bright/dark independently decoded',
        'Existing output, changed and duplicate-field plans are refused without replacing evidence',
        'Encoder failure and whole-stage timeout retain failed/not-attempted dispositions'],
        pixel_levels=levels,synthetic_fixture=True,real_model_calls=0,quality_scoring=False,
        generation_command=generated,preparation_command=command,manifest_sha256=hashlib.sha256(before).hexdigest())
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
