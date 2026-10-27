"""One exact-method source-disjoint replication; frozen localizer and selector."""
import argparse
from datetime import datetime
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];COURSE=ROOT.parent
sys.path.insert(0,str(ROOT/'src'))
from clarify_video.data import digest,write_json,choose_sample,source_video_id,CLIP_SHA,MIRROR,MIRROR_REV
STOP=False
CONFIG={'count':128,'seed':420,'network_payload_cap':2000000000,'per_clip_cap':45000000,'min_free_disk_bytes':5000000000,'bootstrap_resamples':10000,'bootstrap_seed':421,'min_completion':.9,'min_gain':.03,'max_iou7_loss':.01,'max_incremental_ratio':.1}
MANIFESTS=['reports/cpu-adaptation-v1/manifest.json','reports/fresh-retrieval-v1/manifest.json','reports/policy-oracle-v1/manifest.json','reports/policy-followup-v2/manifest.json','reports/human-comparison-v3/manifest.json','data/pilot_manifest.json','outputs/clip-fallback-plan-20261015/manifest.json']


def stop(*args):
    global STOP
    STOP=True


def exclusion_inputs():return [ROOT/name for name in MANIFESTS]+sorted((ROOT/'protocols').glob('clarification-*.json'))


def inventory():
    annotation=ROOT/'vendor/moment_detr/data';train=[json.loads(line) for line in (annotation/'highlight_train_release.jsonl').read_text().splitlines()];validation=[json.loads(line) for line in (annotation/'highlight_val_release.jsonl').read_text().splitlines()]
    excluded={source_video_id(r['vid']) for r in validation}|{'RoripwjYFp8'}
    def walk(value):
        if isinstance(value,dict):
            if 'source_video_id' in value:excluded.add(value['source_video_id'])
            elif 'vid' in value:excluded.add(source_video_id(value['vid']))
            for item in value.values():walk(item)
        elif isinstance(value,list):
            for item in value:walk(item)
    for p in exclusion_inputs():walk(json.loads(p.read_text()))
    eligible={source_video_id(r['vid']) for r in train if source_video_id(r['vid']) not in excluded and 0<r['duration']<=150}
    rows=choose_sample(train,CONFIG['count'],CONFIG['seed'],excluded);files={Path(x['rfilename']).name:x['rfilename'] for x in json.loads((ROOT/'provenance/video_mirror.json').read_text())['siblings']}
    selected=[dict(r,source_video_id=source_video_id(r['vid']),mirror_path=files.get(r['vid']+'.mp4')) for r in rows]
    assert len({r['source_video_id'] for r in selected})==128 and not {r['source_video_id'] for r in selected}&excluded
    return {'queries':selected,'excluded_sources':sorted(excluded),'eligible_sources':len(eligible),'config':CONFIG,'scope':'Prospective project candidate availability on officialTRAIN; upstream model may have trained on sources; no human benefit.'}


def sources():
    files=[Path(__file__).resolve(),ROOT/'scripts/report_clip_fallback.py',ROOT/'src/clarify_video/clip_fallback.py',ROOT/'src/clarify_video/inference.py',ROOT/'src/clarify_video/interaction.py',ROOT/'src/clarify_video/data.py',ROOT/'src/clarify_video/metrics.py',ROOT/'docs/clip-candidate-fallback-plan.md',ROOT/'docs/clip-candidate-fallback-replication-plan.md',ROOT/'tests/e2e_clip_fallback_replication.py',COURSE/'research_stage.py',COURSE/'time-series-benchmark/scripts/run_weather.py',COURSE/'time-series-benchmark/scripts/run_forda_study_queue.py',ROOT/'provenance/video_mirror.json',ROOT/'vendor/moment_detr/data/highlight_train_release.jsonl',ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl']+exclusion_inputs()+sorted((ROOT/'vendor/moment_detr').rglob('*.py'))
    return {str(p):digest(p) for p in files}


def prepare(output):
    assert not output.exists(),'Refuse overwrite of frozen output'
    manifest=inventory();manifest['source_sha256']=sources();manifest['model_sha256']=digest(ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt');manifest['CLIP_sha256']=CLIP_SHA;assert digest(ROOT/'.cache/ViT-B-32.pt')==CLIP_SHA
    output.mkdir(parents=True);write_json(output/'manifest.json',manifest);print(json.dumps({'manifest':str(output/'manifest.json'),'eligible_sources':manifest['eligible_sources'],'planned':128,'manifest_sha256':digest(output/'manifest.json')}))


def setup():
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    import torch
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            p=Path(os.fsdecode(args[0])).absolute()
            if p in [ROOT/'reports/policy-followup-v2/evaluation.json',ROOT/'outputs/policy-followup-v2/evaluation-progress.json']:raise PermissionError('Historical evaluation outcomes stay closed')
    sys.addaudithook(audit)
    return torch


def localizer():
    # The inherited predictor is unchanged; reproduce the frozen constructor with CPU2.
    import torch
    from clarify_video.inference import Localizer
    sys.path.insert(0,str(ROOT/'vendor/moment_detr'))
    from moment_detr.model import build_model
    from run_on_video.data_utils import ClipFeatureExtractor
    model=Localizer.__new__(Localizer);path=ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    with torch.serialization.safe_globals([argparse.Namespace]):checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    args=checkpoint['opt'];args.device='cpu';model.model,_=build_model(args);model.model.load_state_dict(checkpoint['model']);model.model.eval();assert digest(ROOT/'.cache/ViT-B-32.pt')==CLIP_SHA
    model.encoder=ClipFeatureExtractor(model_name_or_path=str(ROOT/'.cache/ViT-B-32.pt'),device='cpu');model.checkpoint_sha=digest(path)
    assert torch.get_num_threads()==torch.get_num_interop_threads()==2
    return model


def qa(output):
    import inspect
    import numpy as np
    from clarify_video.clip_fallback import project_query,replace_third,collect_cases
    from clarify_video.interaction import select_choices
    projection=np.array([[0.,1.],[1.,0.]]);tokens=np.array([[1.,0.],[0.,1.]]);query=project_query(tokens,projection);np.testing.assert_array_equal(query,[1.,0.])
    choices=[{'id':'A','start':0.,'end':1.,'score':.9},{'id':'B','start':1.,'end':2.,'score':.8},{'id':'C','start':2.,'end':3.,'score':.7}]
    frames=np.array([[0.,1.],[0.,1.],[0.,1.],[1.,0.]])
    changed=replace_third(choices,4.,frames,query);assert changed[:2]==choices[:2] and changed[2]['start']==3. and 'score' not in changed[2]
    tie=replace_third(choices,4.,np.ones((4,2)),np.ones(2));assert tie[2]['start']==choices[2]['start']
    edge=replace_third([*choices[:2],dict(choices[2],start=2.5,end=4.)],4.,frames,query);assert edge[2]['end']<=4.;np.testing.assert_allclose(edge[2]['clip_similarity'],2/3,atol=1e-12)
    assert replace_third(choices[:2],4.,frames,query)==choices[:2]
    assert list(inspect.signature(replace_third).parameters)==['choices','duration','video_features','joint_query']
    planned=[{'qid':i,'source_video_id':str(i)} for i in range(3)];cfg={'network_payload_cap':10000,'min_free_disk_bytes':0}
    def interrupted(row,state,persist):state['network_bytes']+=100;persist();raise KeyboardInterrupt()
    partial=output/'partial';partial.mkdir()
    try:collect_cases(planned,partial,interrupted,time.time()+10,lambda:False,cfg)
    except KeyboardInterrupt:pass
    state=json.loads((partial/'collection-state.json').read_text());assert state['in_flight']==0 and state['network_bytes']==100
    try:collect_cases(planned,partial,interrupted,time.time()+10,lambda:False,cfg)
    except ValueError:pass
    else:raise AssertionError('Interrupted case retried')
    # Real case-loop boundaries without media/model work or synthetic outcomes as evidence.
    def plain(row,state,persist):return {'qid':row['qid'],'source_video_id':row['source_video_id']}
    gate=output/'timing-gate';gate.mkdir();many=[{'qid':i,'source_video_id':str(i)} for i in range(16)]
    r=collect_cases(many,gate,plain,time.time()+2,lambda:False,cfg);assert r['status']=='partial' and r['reason']=='timing_gate' and r['attempts']==8
    network=output/'network-cap';network.mkdir()
    def charge(row,state,persist):state['network_bytes']+=100;persist();return plain(row,state,persist)
    r=collect_cases(planned,network,charge,time.time()+10,lambda:False,{'network_payload_cap':100,'min_free_disk_bytes':0});assert r['status']=='partial' and r['attempts']==1 and r['network_bytes']==100
    # A raw urllib3 read failure is an expected missing case, charged before I/O.
    from unittest.mock import patch
    from urllib3.exceptions import ReadTimeoutError
    from clarify_video.clip_fallback import ExpectedCollectionFailure
    class BrokenStream:
        headers={}
        def __init__(self):self.raw=self
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def raise_for_status(self):pass
        def read(self,size):raise ReadTimeoutError(None,'synthetic.invalid','QA interrupted stream')
    budget={'network_bytes':0};reservations=[]
    with patch('requests.get',return_value=BrokenStream()):
        try:fetch({'vid':'CMPE401_SYNTHETIC_QA_TIMEOUT','qid':'QA-TIMEOUT','mirror_path':'synthetic.mp4'},output,budget,lambda:reservations.append(budget['network_bytes']),time.time()+10)
        except ExpectedCollectionFailure:pass
        else:raise AssertionError('Raw timeout was not retained as a failed case')
    assert budget['network_bytes']==65536 and reservations[-1]==65536
    # Cached media must also respect the free-space reserve.
    from types import SimpleNamespace
    fake_root=output/'cached-disk-qa';media=fake_root/'data/videos/QA_CACHED.mp4';media.parent.mkdir(parents=True);media.write_bytes(b'synthetic QA placeholder')
    with patch.dict(globals(),{'ROOT':fake_root}),patch('shutil.disk_usage',return_value=SimpleNamespace(free=0)):
        try:fetch({'vid':'QA_CACHED','qid':'QA-DISK','mirror_path':'synthetic.mp4'},output,{'network_bytes':0},lambda:None,time.time()+10)
        except RuntimeError as error:assert 'disk reserve' in str(error)
        else:raise AssertionError('Cached media bypassed free-space reserve')
    # A cooperative mid-case stop ends cleanly with a retained failed attempt.
    paused=output/'cooperative-stop';paused.mkdir();requested=[False]
    def cooperative(row,state,persist):state['network_bytes']+=80;persist();requested[0]=True;raise InterruptedError('QA stop during download')
    r=collect_cases(planned,paused,cooperative,time.time()+10,lambda:requested[0],cfg)
    assert r['status']=='partial' and r['reason']=='signal' and r['network_bytes']==80 and len(r['failures'])==1 and len(r['unattempted_qids'])==2
    model=localizer();import torch
    texts=['A person opens a door.','A car turns left.']
    with torch.no_grad():
        encoded=model.encoder.tokenizer(texts,context_length=77);raw=model.encoder.clip_extractor.encode_text(encoded)
        for i in range(len(texts)):
            length=int((encoded[i]!=0).sum());cached=torch.nn.functional.normalize(raw['last_hidden_state'][i,:length],dim=-1).numpy();actual=project_query(cached,model.encoder.clip_extractor.text_projection.numpy());expected=torch.nn.functional.normalize(raw['pooler_output'][i],dim=-1).numpy();np.testing.assert_allclose(actual,expected,atol=1e-6,rtol=1e-5)
    video=output/'synthetic.mp4';subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=224x224:rate=2','-t','8','-c:v','libx264','-threads','2','-pix_fmt','yuv420p',str(video)],check=True)
    pred=model.predict(video,'A colorful synthetic test pattern.',8.);choices=select_choices(pred['candidates']);from clarify_video.inference import feature_cache_path
    with np.load(feature_cache_path(pred['video_sha256'],pred['query'])) as f:alt=replace_third(choices,8.,f['video'],project_query(f['text'],model.encoder.clip_extractor.text_projection.detach().numpy()))
    assert alt[:2]==choices[:2] and pred['candidates']
    # Explicit synthetic cached fixtures exercise gain/loss/unchanged reporting.
    fixtures=output/'cases';fixtures.mkdir();np.save(output/'text-projection.npy',projection);committed=[];queries=[]
    base=[{'id':'A','start':0.,'end':1.,'score':.9},{'id':'B','start':1.,'end':2.,'score':.8},{'id':'C','start':2.,'end':3.,'score':.7}]
    for i,ref in enumerate([[3.,4.],[2.,3.],[0.,1.]]):
        ident='QA-'+str(i);features=fixtures/(ident+'.npz');np.savez_compressed(features,video=frames,text=tokens);alternative=replace_third(base,4.,frames,query)
        row={'qid':ident,'source_video_id':ident,'query':'synthetic QA only','duration':4.,'references':[ref],'choices':base,'alternative':alternative,'candidates':base,'baseline_local_seconds':.1,'incremental_seconds':.01,'network_seconds':0.,'saved_features_sha256':digest(features)}
        path=fixtures/(ident+'.json');write_json(path,row);committed.append({'qid':ident,'case_sha256':digest(path)});queries.append({'qid':ident,'source_video_id':ident,'duration':4.,'relevant_windows':[ref]})
    write_json(output/'manifest.json',{'queries':queries,'config':CONFIG,'scope':'synthetic QA only'})
    write_json(output/'collection-state.json',{'status':'complete','reason':None,'rows':committed,'attempts':3,'failures':[],'unattempted_qids':[],'network_bytes':0})
    inv=inventory();assert inv['eligible_sources']>=128
    write_json(output/'result.json',{'status':'complete','qa':True,'actual_CLIP_projection_agrees':True,'real_video_prediction_completed':True,'fractional_bin_edges_and_ties':True,'AB_and_direct_unchanged':True,'reference_free_selector':True,'durable_partial_and_no_retry':True,'exclusions_checked':True,'two_threads_verified':torch.get_num_threads()==2,'eligible_inventory':inv['eligible_sources'],'official_evaluation_read':False})


def fetch(row,output,state,persist,stop_at):
    from clarify_video.clip_fallback import ExpectedCollectionFailure
    import requests
    from urllib3.exceptions import HTTPError
    if not row['mirror_path']:raise ExpectedCollectionFailure('Selected clip missing from pinned mirror')
    path=ROOT/'data/videos'/f'{row["vid"]}.mp4'
    if shutil.disk_usage(ROOT).free<CONFIG['min_free_disk_bytes']:raise RuntimeError('Free disk reserve breached')
    if path.exists():
        if not 0<path.stat().st_size<=CONFIG['per_clip_cap']:raise ExpectedCollectionFailure('Cached video size outside cap')
        return path,0.
    if shutil.disk_usage(ROOT).free<CONFIG['min_free_disk_bytes']:raise RuntimeError('Free disk reserve breached')
    path.parent.mkdir(exist_ok=True);partial=output/(str(row['qid'])+'.mp4.partial');started=time.perf_counter()
    try:
        with requests.get(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}',stream=True,timeout=(10,10)) as response:
            response.raise_for_status();length=int(response.headers.get('Content-Length',0));maximum=min(CONFIG['per_clip_cap'],CONFIG['network_payload_cap']-state['network_bytes'])
            if length>maximum:raise ExpectedCollectionFailure('Clip or remaining network cap exceeded')
            size=0
            with partial.open('wb') as stream:
                while not length or size<length:
                    if STOP or time.time()>=stop_at:raise InterruptedError('Stop during download')
                    allowance=min(65536,maximum-size)
                    if allowance<=0:raise ExpectedCollectionFailure('Network payload cap reached')
                    state['network_bytes']+=allowance;persist();chunk=response.raw.read(allowance);state['network_bytes']-=allowance-len(chunk);persist()
                    if not chunk:break
                    size+=len(chunk);stream.write(chunk)
            if not size or length and size!=length:raise ExpectedCollectionFailure('Incomplete selected video')
        partial.replace(path)
    except (requests.RequestException,HTTPError) as error:raise ExpectedCollectionFailure(type(error).__name__+': '+str(error)) from error
    return path,time.perf_counter()-started


def production(output,stop_at):
    import numpy as np
    from clarify_video.clip_fallback import project_query,replace_third,collect_cases
    from clarify_video.interaction import select_choices
    from clarify_video.inference import feature_cache_path
    cfg=json.loads((output/'config.json').read_text());manifest=json.loads(Path(cfg['manifest']).read_text());assert digest(cfg['manifest'])==cfg['manifest_sha256']
    initialized=time.perf_counter();model=localizer();initialization=time.perf_counter()-initialized
    assert model.checkpoint_sha==manifest['model_sha256']
    projection=model.encoder.clip_extractor.text_projection.detach().numpy();np.save(output/'text-projection.npy',projection)
    cases=output/'cases';cases.mkdir()
    def process(row,state,persist):
        path,network_seconds=fetch(row,output,state,persist,stop_at);start=time.perf_counter();pred=model.predict(path,row['query'],row['duration']);choices=select_choices(pred['candidates']);baseline_seconds=time.perf_counter()-start
        start=time.perf_counter();cache=feature_cache_path(pred['video_sha256'],row['query'])
        with np.load(cache) as data:frames=data['video'].copy();tokens=data['text'].copy()
        query=project_query(tokens,projection);alternative=replace_third(choices,row['duration'],frames,query);incremental_seconds=time.perf_counter()-start
        assert alternative[:2]==choices[:2]
        name=str(row['qid']);np.savez_compressed(cases/(name+'.npz'),video=frames,text=tokens)
        result={**pred,'qid':row['qid'],'source_video_id':row['source_video_id'],'choices':choices,'alternative':alternative,'references':row['relevant_windows'],'baseline_local_seconds':baseline_seconds,'incremental_seconds':incremental_seconds,'network_seconds':network_seconds,'media_bytes':path.stat().st_size,'cache_sha256':digest(cache),'saved_features_sha256':digest(cases/(name+'.npz'))}
        write_json(cases/(name+'.json'),result);print(json.dumps({'completed_qid':row['qid'],'baseline_local_seconds':baseline_seconds,'incremental_seconds':incremental_seconds}),flush=True)
        return {'qid':row['qid'],'source_video_id':row['source_video_id'],'case_sha256':digest(cases/(name+'.json'))}
    state=collect_cases(manifest['queries'],output,process,stop_at,lambda:STOP,CONFIG)
    write_json(output/'result.json',{'status':'complete','scientific_status':state['status'],'reason':state['reason'],'qa':False,'planned':128,'completed':len(state['rows']),'attempted':state['attempts'],'failures':state['failures'],'unattempted_qids':state['unattempted_qids'],'network_bytes':state['network_bytes'],'collection_seconds':state['collection_seconds'],'model_initialization_seconds':initialization,'projection_sha256':digest(output/'text-projection.npy'),'timing_gate':state.get('timing_gate'),'official_evaluation_read':False})


def worker(output,stop_at):
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop);setup();cfg=json.loads((output/'config.json').read_text())
    for name,expected in cfg['source_sha256'].items():
        p=Path(name);assert digest(p)==expected;dest=output/'code-snapshot'/p.relative_to(COURSE);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    assert {k:metadata.version(k) for k in cfg['versions']}==cfg['versions']
    if cfg['qa']:qa(output)
    else:production(output,stop_at)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--qa',action='store_true');parser.add_argument('--prepare',action='store_true');parser.add_argument('--manifest',type=Path);parser.add_argument('--worker',action='store_true');parser.add_argument('--stop-at',type=float);args=parser.parse_args();out=args.output.resolve()
    if args.worker:worker(out,args.stop_at);return
    if args.prepare:prepare(out);return
    cfg={'worker_script':str(Path(__file__).resolve()),'qa':args.qa,'source_sha256':sources(),'experiment_family':'clip-fallback-replication-20261015'}
    cfg['versions']=json.loads(subprocess.check_output([str(ROOT/'.venv/bin/python'),'-c',"import json,importlib.metadata as m;print(json.dumps({x:m.version(x) for x in ['numpy','torch','requests']}))"],text=True))
    if not args.qa:
        assert args.manifest;manifest=args.manifest.resolve();frozen=json.loads(manifest.read_text());assert frozen['source_sha256']==cfg['source_sha256'],'Source changed after manifest freeze';assert frozen['config']==CONFIG
        qas=sorted((ROOT/'outputs').glob('clip-fallback-replication-qa-*/e2e-receipt.json'));assert qas and json.loads(qas[-1].read_text())['passed']
        verified=json.loads((qas[-1].parent/'config.json').read_text());assert verified['source_sha256']==cfg['source_sha256'] and verified['versions']==cfg['versions']
        cfg.update(manifest=str(manifest),manifest_sha256=digest(manifest))
    sys.path.insert(0,str(COURSE));from research_stage import run_stage
    from zoneinfo import ZoneInfo
    cutoff=datetime(2026,10,16,8,45,tzinfo=ZoneInfo('America/Vancouver')).timestamp();window=min(180 if args.qa else 1800,cutoff-time.time());assert window>30
    control=run_stage(out,cfg,window,ROOT/'.venv/bin/python');print(json.dumps(control,indent=2))
    if control['status']!='complete':raise SystemExit(1)


if __name__=='__main__':main()
