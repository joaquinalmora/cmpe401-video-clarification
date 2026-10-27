"""Synthetic global-embedding -> relevance -> coordinator process proof.

Failures include confusing token and global features, wrong dimensions, zero
norms, missing/shifted frame times, nonfinite vectors and privileged fields.
These fabricated vectors are not real CLIP extraction or quality evidence.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'scripts/score_long_video_index.py'


def run(output):
    output.mkdir(parents=True,exist_ok=False)
    times=list(range(0,300,2))
    vectors=[[2 if t<120 else 0 if t<240 else -2,0 if t<120 or t>=240 else 4]+[0]*510 for t in times]
    inputs=dict(scope='long-video-global-features-v1',embedding_space='clip-global-projected-v1',
        preprocessing='rgb224-bicubic-centercrop-v1',source_id='synthetic-feature-300',
        video_sha256='a'*64,duration=300,query='Synthetic feature fixture',encoder_sha256='c'*64,
        frame_times=times,video_features=vectors,query_feature=[3,0]+[0]*510)

    def process(name,data,success=True):
        source,destination=output/(name+'-input.json'),output/(name+'.json')
        source.write_text(json.dumps(data,allow_nan=False)+'\n')
        before=hashlib.sha256(source.read_bytes()).hexdigest()
        result=subprocess.run([sys.executable,'-I','-B',str(CLI),'--input',str(source),'--output',str(destination)],capture_output=True,text=True,timeout=15)
        (output/(name+'.log')).write_text(result.stdout+result.stderr)
        assert (result.returncode==0)==success,result.stdout+result.stderr
        assert hashlib.sha256(source.read_bytes()).hexdigest()==before
        if success:return json.loads(destination.read_text())
        assert not destination.exists()

    scored=process('known-cosines',inputs)
    assert scored['window_frame_counts']==[75,75,30]
    assert all(math.isclose(e['relevance'],v,abs_tol=1e-12) for e,v in zip(scored['index']['entries'],[.8,-.2,-1]))
    assert scored['frame_cosines']==[1]*60+[0]*60+[-1]*30
    assert scored['real_encoder_calls']==0
    request=dict(source_id=inputs['source_id'],video_sha256=inputs['video_sha256'],duration=300,
        query=inputs['query'],checkpoint_sha256='b'*64,method='coarse',call_budget=2,coarse_index=scored['index'])
    path=output/'plan-input.json';path.write_text(json.dumps(request))
    result=subprocess.run([sys.executable,'-I','-B',str(ROOT/'scripts/long_video.py'),'plan','--input',str(path),'--output',str(output/'plan.json')],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr
    assert [r['window_id'] for r in json.loads((output/'plan.json').read_text())['state']['requests']]==[0,1]
    reverse=process('reverse-query',inputs|{'query_feature':[-3,0]+[0]*510})
    assert all(math.isclose(e['relevance'],v,abs_tol=1e-12) for e,v in zip(reverse['index']['entries'],[-.8,.2,1]))
    checks=['Global cosine normalization and half-open window means produce the independent .8/-.2/-1 fixture',
            'Feature-scored index feeds the actual bounded coordinator; reversed global query reverses relevance']
    for name,changed in [('token-space',{'embedding_space':'localizer-token-features'}),
                         ('zero-query',{'query_feature':[0]*512}),
                         ('token-rows',{'query_feature':[[1]*512]*77}),
                         ('target',{'target':[140,150]}),
                         ('shifted-times',{'frame_times':[t+1 for t in times]})]:
        process('deny-'+name,inputs|changed,False)
    bad=copy.deepcopy(inputs);bad['video_features'][0]=[1]*511
    process('deny-image-dimension',bad,False)
    bad=copy.deepcopy(inputs);bad['video_features'][0]=[0]*512
    process('deny-zero-image',bad,False)
    checks.append('Token/global confusion, missing dimensions, zero norms, shifted grid and privileged fields are refused')
    receipt=dict(status='passed',checks=checks,synthetic_fixture=True,real_model_calls=0,real_encoder_calls=0,
                 source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [CLI,ROOT/'src/clarify_video/long_video_index.py',Path(__file__).resolve()]})
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    print(json.dumps(run(parser.parse_args().output.resolve()),indent=2))
