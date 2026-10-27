"""Frozen CLIP features with released or locally adapted Moment-DETR weights."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .data import CLIP_SHA, ROOT, SOURCE_REV, digest, write_json
from .metrics import evaluate, normalize_candidates


def feature_cache_path(video_sha, query):
    # Keep the historical cache tag; the upstream demo actually retains up to 77 text tokens.
    key = hashlib.sha256(json.dumps([video_sha, query, CLIP_SHA, SOURCE_REV,
        'fps=.5;crop=224;normalize;max_text=32']).encode()).hexdigest()
    return ROOT / '.cache/features' / f'{key}.npz'


def load_adapted_state(path):
    payload = torch.load(path, map_location='cpu', weights_only=True)
    if payload.get('config', {}).get('source_revision') != SOURCE_REV:
        raise ValueError('Adapted checkpoint source revision does not match this baseline')
    return payload['model']


class Localizer:
    def __init__(self, adapted_checkpoint=None):
        torch.set_num_threads(4)
        sys.path.insert(0,str(ROOT/'vendor/moment_detr'))
        from moment_detr.model import build_model
        from run_on_video.data_utils import ClipFeatureExtractor
        checkpoint_path=ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt/model_best.ckpt'
        with torch.serialization.safe_globals([argparse.Namespace]):
            checkpoint=torch.load(checkpoint_path,map_location='cpu',weights_only=True)
        args=checkpoint['opt']
        args.device='cpu'
        self.model,_=build_model(args)
        self.model.load_state_dict(checkpoint['model'])
        if adapted_checkpoint is not None:
            self.model.load_state_dict(load_adapted_state(adapted_checkpoint))
        self.model.eval()
        if digest(ROOT/'.cache/ViT-B-32.pt') != CLIP_SHA:
            raise ValueError('CLIP checkpoint integrity check failed')
        self.encoder=ClipFeatureExtractor(model_name_or_path=str(ROOT/'.cache/ViT-B-32.pt'),device='cpu')
        self.checkpoint_sha=digest(adapted_checkpoint or checkpoint_path)

    @torch.no_grad()
    def predict(self,video_path,query,duration=None):
        import ffmpeg
        from moment_detr.span_utils import span_cxw_to_xx
        path=Path(video_path)
        if not query.strip():
            raise ValueError('Query cannot be empty')
        try:
            probe=ffmpeg.probe(str(path))
        except ffmpeg.Error as exc:
            raise ValueError(f'Cannot inspect video: {path.name}') from exc
        actual_duration=float(probe['format']['duration'])
        if actual_duration > 151 or actual_duration <= 0:
            raise ValueError('This checkpoint supports clips up to 150 seconds; trim or segment longer videos first')
        if duration is not None and abs(actual_duration-duration)>2:
            raise ValueError(f'Video/annotation duration mismatch: {actual_duration} vs {duration}')
        duration=duration or actual_duration
        video_sha=digest(path)
        cache=feature_cache_path(video_sha,query)
        start=time.perf_counter()
        cache_hit=cache.exists()
        if cache_hit:
            with np.load(cache,allow_pickle=False) as data:
                vf=torch.from_numpy(data['video'].copy())
                tf=torch.from_numpy(data['text'].copy())
        else:
            try:
                vf=F.normalize(self.encoder.encode_video(str(path),bsz=16),dim=-1)
            except ffmpeg.Error as exc:
                raise ValueError(f'Cannot decode video: {path.name}') from exc
            tf=F.normalize(self.encoder.encode_text([query])[0],dim=-1)
            cache.parent.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(cache,video=vf.numpy(),text=tf.numpy())
        if not (0 < len(vf) <= 75) or not torch.isfinite(vf).all() or not torch.isfinite(tf).all():
            raise ValueError('Invalid cached feature sequence')
        feature_seconds=time.perf_counter()-start
        n=len(vf)
        st=torch.arange(n)/n
        video=torch.cat([vf,torch.stack([st,st+1/n],dim=1)],dim=1).unsqueeze(0)
        start=time.perf_counter()
        output=self.model(src_vid=video,src_vid_mask=torch.ones(1,n),src_txt=tf.unsqueeze(0),src_txt_mask=torch.ones(1,len(tf)))
        spans=span_cxw_to_xx(output['pred_spans'][0])*(n*2)
        scores=output['pred_logits'][0].softmax(-1)[:,0]
        candidates=normalize_candidates(torch.cat([spans,scores[:,None]],dim=1).tolist(),duration)
        return {'query':query,'duration':duration,'actual_media_duration':actual_duration,
                'video_sha256':video_sha,'candidates':candidates,'feature_cache_hit':cache_hit,
                'feature_seconds':feature_seconds,'localizer_seconds':time.perf_counter()-start,
                'checkpoint_sha256':self.checkpoint_sha}


def run_pilot():
    manifest=json.loads((ROOT/'data/pilot_manifest.json').read_text())
    started=time.perf_counter()
    localizer=Localizer()
    rows,errors=[],[]
    for i,query in enumerate(manifest['queries']):
        try:
            result=localizer.predict(ROOT/'data/videos'/f'{query["vid"]}.mp4',query['query'],query['duration'])
            result.update(qid=query['qid'],vid=query['vid'],source_video_id=query['source_video_id'],
                          references=query['relevant_windows'],split=manifest['split'])
            rows.append(result)
            print(f'{i+1}/{manifest["count"]} localized {query["qid"]}',flush=True)
        except (OSError,ValueError,RuntimeError) as exc:
            errors.append({'qid':query['qid'],'vid':query['vid'],'error':str(exc)})
            print(f'{i+1}/{manifest["count"]} FAILED {query["qid"]}: {exc}',flush=True)
        write_json(ROOT/'outputs/baseline.json',{'rows':rows,'errors':errors})
    report={'schema_version':1,'run_id':f'qv-val-{manifest["count"]}-seed-{manifest["seed"]}',
            'scope':'Exploratory official-validation subset. Released checkpoint was selected on validation; not an independent test-set result.',
            'model':'Moment-DETR CLIP-only released checkpoint; frozen CLIP; no fine-tuning in this run',
            'device':'cpu','torch_version':torch.__version__,'source_revision':SOURCE_REV,
            'checkpoint_sha256':localizer.checkpoint_sha,'metrics':evaluate(rows,manifest['count']),
            'total_seconds':time.perf_counter()-started,'manifest':manifest,'rows':rows,'errors':errors,
            'clarification_status':'No learned clarification policy. Human review is separate from these baseline predictions.'}
    write_json(ROOT/'outputs/baseline.json',report)
    write_json(ROOT/'reports/baseline_validation.json',report)
    print(json.dumps(report['metrics'],indent=2))
    return report
