"""Owned bounded predictor for the portfolio studio; synthetic path is stdlib only.

Real inference is a separate runtime from historical feature-crop experiments.
No training, annotation or participant input is accepted by this interface.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
FIELDS={'backend','operation','query','duration','media_path','video_sha256','checkpoint_sha256','region','cache_directory','fixture_scenario','fixture_delay'}
MODEL_LIBRARIES=('torch','numpy','scipy','transformers','clip','tensorflow','jax','sklearn')


def permitted(path):
    path=Path(path)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    result=path.resolve()
    if 'Confidential' in result.parts or not result.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation output paths only')
    return result


def _number(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):raise ValueError('Finite number required')
    return value


def _digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):result.update(chunk)
    return result.hexdigest()


def _save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n');stream.flush();os.fsync(stream.fileno())


def _remaining(stop_at):
    remaining=stop_at-time.time()
    if remaining<=0:raise TimeoutError('Studio predictor deadline')
    return remaining


def _validate(request):
    if not isinstance(request,dict) or set(request)!=FIELDS:raise ValueError('Exact target-free predictor request required')
    if request['backend'] not in ['synthetic','moment_detr'] or request['operation'] not in ['initial','recovery']:raise ValueError('Supported backend/operation required')
    if not isinstance(request['query'],str) or not request['query'].strip() or len(request['query'])>500:raise ValueError('Nonempty query up to500 characters required')
    duration=_number(request['duration'])
    if not 0<duration<=150:raise ValueError('Clip duration must be in(0,150]')
    for key in ['video_sha256','checkpoint_sha256']:
        if not isinstance(request[key],str) or not re.fullmatch('[a-fA-F0-9]{64}',request[key]):raise ValueError('SHA256 provenance required')
    region=request['region']
    if not isinstance(region,list) or len(region)!=2:raise ValueError('Two-element absolute ROI required')
    left,right=map(_number,region)
    if not 0<=left<right<=duration or request['operation']=='initial' and region!=[0,duration]:raise ValueError('Invalid initial/recovery ROI')
    if request['fixture_scenario'] not in ['normal','slow','failure','empty']:raise ValueError('Unknown fixture scenario')
    delay=_number(request['fixture_delay'])
    if not 0<=delay<=60:raise ValueError('Bounded fixture delay required')
    if request['backend']=='moment_detr' and request['fixture_scenario']!='normal':raise ValueError('Fixture injection is synthetic only')
    for key in ['media_path','cache_directory']:
        if not isinstance(request[key],str) or not request[key]:raise ValueError('Explicit local path required')
    media=permitted(request['media_path']);cache=permitted(request['cache_directory'])
    return media,cache


def _probe(path,stop_at):
    command=['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_entries','format=duration:stream=codec_type,width,height,duration','-of','json',str(path)]
    response=subprocess.run(command,capture_output=True,text=True,check=True,timeout=_remaining(stop_at))
    info=json.loads(response.stdout);duration=float(info['format']['duration'])
    if not math.isfinite(duration) or not 0<duration<=150:raise ValueError('Decoded clip duration must be in(0,150]')
    if not any(s['codec_type']=='video' for s in info['streams']):raise ValueError('Video stream required')
    return duration,info


def _synthetic(request,stop_at):
    if any(name in sys.modules for name in MODEL_LIBRARIES):raise RuntimeError('Synthetic predictor must not load model/numerical libraries')
    if request['duration']!=12:raise ValueError('Synthetic fixture uses twelve-second clips')
    scenario=request['fixture_scenario']
    if scenario=='failure':raise RuntimeError('Synthetic studio predictor failure')
    if scenario=='slow':
        until=time.monotonic()+request['fixture_delay']
        while time.monotonic()<until:time.sleep(min(.05,until-time.monotonic(),_remaining(stop_at)))
    if request['operation']=='initial':
        if scenario=='empty':raise ValueError('Initial prediction cannot be empty')
        candidates=[dict(start=4.,end=6.,score=.8-i*.01) for i in range(10)]
    elif scenario=='empty':candidates=[]
    elif request['region']==[6,12]:candidates=[dict(start=8.,end=10.,score=.9)]
    else:
        left,right=request['region'];width=min(2.,right-left);start=(left+right-width)/2
        candidates=[dict(start=start,end=start+width,score=.9)]
    return candidates,dict(synthetic_fixture=True,forbidden_model_imports_loaded=[n for n in MODEL_LIBRARIES if n in sys.modules],
                           cache_hit=False,cache_sha256=None,torch_intra_threads=None,torch_inter_threads=None,
                           initialization_seconds=0.,feature_seconds=0.,localizer_seconds=0.,video_encoding_requests=0,text_encoding_requests=0,localizer_calls=0),{}


def run_request(request,output,stop_at):
    """One validated request; append only a fresh result to the owned stage folder."""
    began=time.monotonic();media,cache=_validate(request);output=permitted(output)
    stop_at=_number(stop_at);_remaining(stop_at)
    if output.exists() and not output.is_dir():raise ValueError('Output stage must be a directory')
    if (output/'result.json').exists():raise ValueError('Fresh stage result required')
    if _digest(media)!=request['video_sha256']:raise ValueError('Source media hash mismatch')
    actual_duration,_=_probe(media,stop_at)
    if abs(actual_duration-request['duration'])>.15:raise ValueError('Source duration differs by more than0.15seconds')
    output.mkdir(parents=True,exist_ok=True)
    if request['backend']=='synthetic':candidates,resources,extra=_synthetic(request,stop_at)
    else:candidates,resources,extra=_real(request,media,cache,output,stop_at)
    _remaining(stop_at)
    prediction={k:request[k] for k in ['query','duration','video_sha256','checkpoint_sha256','backend']};prediction['region']=list(request['region']);prediction['candidates']=candidates
    from .studio_session import _prediction
    _prediction(prediction,initial=request['operation']=='initial')
    resources.update(total_seconds=time.monotonic()-began,cpu_threads=2,actual_source_duration=actual_duration)
    result=dict(status='complete',prediction=prediction,resources=resources,provenance=dict(original_media_sha256=request['video_sha256'],
                source_sha256=_owned_sources(),**extra),real_model_calls=0 if request['backend']=='synthetic' else 1)
    _save(output/'result.json',result);return result


CLIP_SHA='40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
UPSTREAM_REVISION='b7e553ac3b0c898ee6b85e03ee507c064eab89ca'
THREAD_RECIPE=dict(torch_intra=2,torch_inter=2,decoder=1,filter=1,filter_complex=1,encoder_output=1)
PREPROCESS=dict(framerate=.5,size=224,centercrop=True,video_batch=16,text_context_length=77,
                normalize_video_and_text=True,short_clip_fps='2/max(int(duration),1) below2.1seconds')


def _owned_sources():
    paths=[Path(__file__).resolve(),ROOT/'scripts/video_studio_model.py',*[ROOT/'src/clarify_video'/(name+'.py') for name in ['studio_runtime','studio_session','feedback_protocol','metrics']]]
    return {str(path):_digest(path) for path in paths}


def _global_candidates(request,windows):
    """Map already converted crop-relative endpoint seconds, never cx/width."""
    from .metrics import normalize_candidates
    left,right=request['region']
    mapped=[[max(left,left+start),min(right,left+end),score] for start,end,score in windows]
    return [{key:c[key] for key in ['start','end','score']} for c in normalize_candidates(mapped,request['duration'])[:10]]


def _load_cache_json(path):
    def unique(pairs):
        value={}
        for key,item in pairs:
            if key in value:raise ValueError('Duplicate cache metadata field')
            value[key]=item
        return value
    def nonfinite(value):raise ValueError('Nonfinite cache metadata')
    return json.loads(path.read_text(),object_pairs_hook=unique,parse_constant=nonfinite)


def _real(request,media,cache,output,stop_at):
    import argparse
    import types
    began=time.monotonic();_remaining(stop_at)
    checkpoint=ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
    clip_checkpoint=ROOT/'.cache/ViT-B-32.pt'
    if _digest(checkpoint)!=request['checkpoint_sha256']:raise ValueError('Released localizer checkpoint hash mismatch')
    if _digest(clip_checkpoint)!=CLIP_SHA:raise ValueError('Pinned CLIP checkpoint hash mismatch')
    vendor=ROOT/'vendor/moment_detr'
    from .studio_runtime import vendor_sources
    upstream_sources=vendor_sources()
    upstream_hash=hashlib.sha256(json.dumps(upstream_sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    import torch
    import numpy as np
    import torch.nn.functional as F
    torch.set_num_threads(2)
    if torch.get_num_interop_threads()!=2:torch.set_num_interop_threads(2)
    if torch.get_num_threads()!=2 or torch.get_num_interop_threads()!=2:raise RuntimeError('Exact two-thread Torch runtime required')
    sys.path.insert(0,str(vendor))
    from moment_detr.model import build_model
    from moment_detr.span_utils import span_cxw_to_xx
    _remaining(stop_at)
    crop_command=None;crop_duration=None;crop_seconds=0.;retrieval_media=media
    if request['operation']=='recovery':
        crop_began=time.monotonic();left,right=request['region'];retrieval_media=output/'crop.mp4'
        crop_command=['ffmpeg','-nostdin','-v','error','-threads','1','-protocol_whitelist','file,pipe','-i',str(media),
                      '-ss',str(left),'-t',str(right-left),'-map','0:v:0','-an','-c:v','libx264','-pix_fmt','yuv420p',
                      '-threads','1','-filter_threads','1','-filter_complex_threads','1','-movflags','+faststart','-n',str(retrieval_media)]
        subprocess.run(crop_command,capture_output=True,check=True,timeout=_remaining(stop_at))
        crop_duration,_=_probe(retrieval_media,stop_at)
        if abs(crop_duration-(right-left))>.15:raise ValueError('Measured re-encoded crop duration differs by more than0.15seconds')
        crop_seconds=time.monotonic()-crop_began
    retrieved_sha=_digest(retrieval_media)
    recipe=dict(schema_version=1,original_media_sha256=request['video_sha256'],retrieval_media_sha256=retrieved_sha,
                region=request['region'],query=request['query'],CLIP_sha256=CLIP_SHA,upstream_revision=UPSTREAM_REVISION,
                upstream_source_sha256=upstream_hash,owned_runtime_source_sha256=_owned_sources(),preprocessing=PREPROCESS,threads=THREAD_RECIPE)
    key=hashlib.sha256(json.dumps(recipe,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    entry=permitted(cache/key);features=entry/'features.npz';metadata=entry/'manifest.json';hit=entry.exists()
    if hit:
        details=_load_cache_json(metadata)
        if set(details)!={'key','recipe','feature_sha256'} or details['key']!=key or details['recipe']!=recipe or _digest(features)!=details['feature_sha256']:
            raise ValueError('Owned feature cache provenance/hash mismatch')
    with torch.serialization.safe_globals([argparse.Namespace]):
        payload=torch.load(checkpoint,map_location='cpu',weights_only=True)
    options=payload['opt'];options.device='cpu'
    model,_=build_model(options);model.load_state_dict(payload['model']);model.eval()
    initialization_seconds=time.monotonic()-began-crop_seconds
    decode_commands=[];video_requests=text_requests=0;clip_initialization_seconds=0.;feature_began=time.monotonic()
    with torch.no_grad():
        if hit:
            with np.load(features,allow_pickle=False) as stored:
                if set(stored.files)!={'video','text'}:raise ValueError('Exact owned feature arrays required')
                vf=torch.from_numpy(stored['video'].copy());tf=torch.from_numpy(stored['text'].copy())
        else:
            from run_on_video.data_utils import ClipFeatureExtractor
            clip_began=time.monotonic()
            encoder=ClipFeatureExtractor(framerate=.5,size=224,centercrop=True,model_name_or_path=str(clip_checkpoint),device='cpu')
            clip_initialization_seconds=time.monotonic()-clip_began
            initialization_seconds+=clip_initialization_seconds;feature_began+=clip_initialization_seconds
            def read_video_limited(loader,path):
                import ffmpeg
                duration,info=_probe(Path(path),stop_at)
                stream=next(s for s in info['streams'] if s['codec_type']=='video')
                height,width=loader._get_output_dim(int(stream['height']),int(stream['width']))
                fps=loader.framerate
                if 0<duration<1/fps+.1:fps=2/max(int(duration),1)
                graph=ffmpeg.input(str(path),threads=1,protocol_whitelist='file,pipe').filter('fps',fps=fps).filter('scale',width,height)
                if loader.centercrop:graph=graph.crop(int((width-loader.size)/2),int((height-loader.size)/2),loader.size,loader.size)
                graph=graph.output('pipe:',format='rawvideo',pix_fmt='rgb24',threads=1).global_args('-nostdin','-v','error','-filter_threads','1','-filter_complex_threads','1')
                command=graph.compile();decode_commands.append(command)
                raw=subprocess.run(command,capture_output=True,check=True,timeout=_remaining(stop_at)).stdout
                if loader.centercrop and isinstance(loader.size,int):height=width=loader.size
                if not raw or len(raw)%(height*width*3):raise ValueError('Complete nonempty decoded RGB frames required')
                frames=len(raw)//(height*width*3)
                if not 0<frames<=75:raise ValueError('Bounded decoded frame sequence required')
                return torch.from_numpy(np.frombuffer(raw,np.uint8).reshape([-1,height,width,3]).astype('float32')).permute(0,3,1,2)
            encoder.video_loader.read_video_from_file=types.MethodType(read_video_limited,encoder.video_loader)
            _remaining(stop_at);video_requests=1;vf=F.normalize(encoder.encode_video(str(retrieval_media),bsz=16),dim=-1)
            _remaining(stop_at);text_requests=1;tf=F.normalize(encoder.encode_text([request['query']])[0],dim=-1)
        if vf.ndim!=2 or tf.ndim!=2 or not 0<len(vf)<=75 or not 0<len(tf)<=77 or vf.shape[1]!=512 or tf.shape[1]!=512 or vf.dtype!=torch.float32 or tf.dtype!=torch.float32 or not torch.isfinite(vf).all() or not torch.isfinite(tf).all():
            raise ValueError('Finite float32 CLIP video/text features in pinned dimensions required')
        if not hit:
            staging=output/'feature-cache-entry';staging.mkdir()
            with (staging/'features.npz').open('xb') as stream:
                np.savez_compressed(stream,video=vf.cpu().numpy(),text=tf.cpu().numpy());stream.flush();os.fsync(stream.fileno())
            details=dict(key=key,recipe=recipe,feature_sha256=_digest(staging/'features.npz'))
            _save(staging/'manifest.json',details)
            cache.mkdir(parents=True,exist_ok=True)
            if entry.exists():raise ValueError('Owned cache entry appeared concurrently; preserve both attempts')
            staging.rename(entry)
        feature_seconds=time.monotonic()-feature_began;_remaining(stop_at)
        n=len(vf);starts=torch.arange(n)/n
        video=torch.cat([vf,torch.stack([starts,starts+1/n],dim=1)],dim=1).unsqueeze(0)
        head_began=time.monotonic()
        outputs=model(src_vid=video,src_vid_mask=torch.ones(1,n),src_txt=tf.unsqueeze(0),src_txt_mask=torch.ones(1,len(tf)))
        if not all(torch.isfinite(outputs[name]).all() for name in ['pred_spans','pred_logits']):raise ValueError('Finite localizer predictions required')
        # The head's normalized center/width tensor is converted ONCE here to
        # crop-relative endpoint seconds, matching the pinned released runtime.
        endpoints=span_cxw_to_xx(outputs['pred_spans'][0])*(n*2)
        scores=outputs['pred_logits'][0].softmax(-1)[:,0]
        endpoint_seconds=torch.cat([endpoints,scores[:,None]],dim=1).tolist()
        candidates=_global_candidates(request,endpoint_seconds)
        localizer_seconds=time.monotonic()-head_began
    _remaining(stop_at)
    resources=dict(synthetic_fixture=False,cache_hit=hit,cache_key=key,cache_sha256=_digest(features),cache_manifest_sha256=_digest(metadata),
                   torch_intra_threads=torch.get_num_threads(),torch_inter_threads=torch.get_num_interop_threads(),
                   initialization_seconds=initialization_seconds,clip_initialization_seconds=clip_initialization_seconds,crop_seconds=crop_seconds,feature_seconds=feature_seconds,localizer_seconds=localizer_seconds,
                   video_encoding_requests=video_requests,text_encoding_requests=text_requests,localizer_calls=1,
                   frames=len(vf),text_tokens=len(tf),decoder_recipe=THREAD_RECIPE,decode_ffmpeg_arguments=decode_commands,
                   preprocessing=PREPROCESS,cache_path=str(entry),cached_feature_arrays_verified=True)
    provenance=dict(released_checkpoint_sha256=request['checkpoint_sha256'],CLIP_sha256=CLIP_SHA,declared_upstream_revision=UPSTREAM_REVISION,
                    upstream_source_sha256=upstream_sources,feature_recipe=recipe,retrieval_media_sha256=retrieved_sha,
                    crop_sha256=retrieved_sha if request['operation']=='recovery' else None,crop_ffmpeg_arguments=crop_command,
                    measured_crop_duration=crop_duration,crop_reencoded=request['operation']=='recovery',
                    localizer_endpoint_coordinate_system='crop-relative start/end seconds, then ROI offset and clipping',
                    historical_feature_crop_runtime=False)
    return candidates,resources,provenance
