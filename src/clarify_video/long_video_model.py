"""Model-side long-video helpers; live calls require an outer guarded worker.

Importing this module never imports an ML stack. Synthetic mode is a separate
fixture backend and cannot relax the historical twelve-second model fixture.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from . import studio_model

ROOT = Path(__file__).resolve().parents[2]
CLIP_SHA = '40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
COUNTERS = ['image_batches_issued', 'image_batches_confirmed', 'image_frames_issued',
            'image_frames_confirmed', 'text_issued', 'text_confirmed']


def _stage(output, stop_at, mode):
    output = studio_model.permitted(output)
    studio_model._number(stop_at)
    studio_model._remaining(stop_at)
    if mode not in ['synthetic', 'live']:
        raise ValueError('Explicit synthetic or live helper mode required')
    if not output.is_dir() or (output / 'result.json').exists():
        raise ValueError('Owned stage directory and fresh result required')
    if mode == 'synthetic' and any(name in sys.modules for name in studio_model.MODEL_LIBRARIES):
        raise RuntimeError('Synthetic long-window helpers must not load ML/numerical libraries')
    return output


def _save(path, value):
    studio_model._save(path, value)


def _source_bindings():
    paths = [Path(__file__).resolve(), ROOT / 'scripts/prepare_long_video_frames.py',
             ROOT / 'scripts/prepare_long_video_media.py', ROOT / 'src/clarify_video/studio_model.py']
    return {str(path): studio_model._digest(path) for path in paths}


def _live_features(raw, query, progress, counters, stop_at):
    """Pinned projected global CLIP features; outer supervision enforces limits."""
    checkpoint = ROOT / '.cache/ViT-B-32.pt'
    if studio_model._digest(checkpoint) != CLIP_SHA:
        raise ValueError('Pinned local CLIP checkpoint required; no download/bootstrap')
    os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                      VECLIB_MAXIMUM_THREADS='2')
    import torch
    torch.set_num_threads(2)
    if torch.get_num_interop_threads() != 2:
        torch.set_num_interop_threads(2)
    if torch.get_num_threads() != 2 or torch.get_num_interop_threads() != 2:
        raise RuntimeError('Exact two-thread Torch setup required before model construction')
    sys.path.insert(0, str(ROOT / 'vendor/moment_detr'))
    from run_on_video import clip
    from run_on_video.clip.clip import _tokenizer
    bpe_tokens = _tokenizer.encode(query)
    if len(bpe_tokens) > 30:
        raise ValueError('Operational query must fit the frozen30-content-token recipe')
    tokens = clip.tokenize([query], context_length=77, max_valid_length=32)
    token_ids = tokens[0].tolist()
    token_hash = hashlib.sha256(json.dumps(token_ids, separators=(',', ':')).encode()).hexdigest()
    _save(progress / 'tokenization.json', dict(context_length=77, max_valid_length=32,
        content_tokens=len(bpe_tokens), token_ids=token_ids, token_ids_sha256=token_hash, truncated=False))
    studio_model._remaining(stop_at)
    model, _ = clip.load(str(checkpoint), device='cpu', jit=False)
    model.float().eval()
    studio_model._remaining(stop_at)
    rgb = torch.frombuffer(bytearray(raw), dtype=torch.uint8).reshape(150, 224, 224, 3)
    means = torch.tensor([.48145466, .4578275, .40821073], dtype=torch.float32).reshape(1, 3, 1, 1)
    deviations = torch.tensor([.26862954, .26130258, .27577711], dtype=torch.float32).reshape(1, 3, 1, 1)
    sequence = 0

    def forward(kind, count, action):
        nonlocal sequence
        studio_model._remaining(stop_at)
        stem = f'{sequence:03d}-{kind}'
        sequence += 1
        _save(progress / (stem + '-issued.json'), dict(kind=kind, frames=count, issued=True))
        if kind == 'image':
            counters['image_batches_issued'] += 1
            counters['image_frames_issued'] += count
        else:
            counters['text_issued'] += 1
        studio_model._remaining(stop_at)
        result = action()
        _save(progress / (stem + '-confirmed.json'), dict(kind=kind, frames=count, forward_returned=True))
        if kind == 'image':
            counters['image_batches_confirmed'] += 1
            counters['image_frames_confirmed'] += count
        else:
            counters['text_confirmed'] += 1
        studio_model._remaining(stop_at)
        return result

    with torch.no_grad():
        projected = forward('text', 0, lambda: model.encode_text(tokens)['pooler_output'])
        if projected.shape != (1, 512) or not torch.isfinite(projected).all() or torch.linalg.vector_norm(projected[0]) <= 0:
            raise ValueError('Finite nonzero projected global text embedding required')
        text = projected[0].float().cpu().tolist()
        images = []
        for first in range(0, 150, 16):
            stop = min(first + 16, 150)
            batch = rgb[first:stop].permute(0, 3, 1, 2).to(dtype=torch.float32) / 255
            batch = (batch - means) / deviations
            projected = forward('image', stop-first, lambda: model.encode_image(batch))
            if (projected.shape != (stop-first, 512) or not torch.isfinite(projected).all() or
                not torch.all(torch.linalg.vector_norm(projected, dim=1) > 0)):
                raise ValueError('Finite nonzero projected global image embeddings required')
            images.extend(projected.float().cpu().tolist())
    return images, text, dict(token_ids_sha256=token_hash, token_ids=token_ids,
        content_tokens=len(bpe_tokens), truncated=False, context_length=77, max_valid_length=32,
        image_batch=16, torch_intra_threads=2, torch_inter_threads=2,
        normalization_mean=means.reshape(3).tolist(), normalization_std=deviations.reshape(3).tolist(),
        pixel_conversion='float32 RGB/255; channel normalization; scorer applies L2 to projected features')


def coarse(source, source_id, query, output, stop_at, mode):
    began = time.monotonic()
    output = _stage(output, stop_at, mode)
    source = studio_model.permitted(source)
    for text, limit in [(source_id, 200), (query, 500)]:
        if not isinstance(text, str) or not text.strip() or len(text) > limit:
            raise ValueError('Nonempty bounded source identity and query required')
    source_sha = studio_model._digest(source)
    sys.path.insert(0, str(ROOT / 'scripts'))
    from prepare_long_video_frames import prepare
    request_path = output / 'frame-request.json'
    _save(request_path, dict(source_id=source_id, video_sha256=source_sha, duration=300))
    frames = prepare(request_path, source, output / 'frames', min(90, studio_model._remaining(stop_at)))
    raw = Path(frames['raw_path']).read_bytes()
    if studio_model._digest(Path(frames['raw_path'])) != frames['raw_sha256']:
        raise ValueError('Prepared coarse frame bytes differ')
    studio_model._remaining(stop_at)
    progress = output / 'encoder-progress'; progress.mkdir()
    counters = dict.fromkeys(COUNTERS, 0)
    _save(progress / 'request-plan.json', dict(mode=mode, selected_frames=150,
        image_batch=16, intended_image_batches=10 if mode == 'live' else 0,
        intended_text_forwards=1 if mode == 'live' else 0))
    if mode == 'synthetic':
        size = 224 * 224 * 3
        images = [[raw[i * size] / 255, 1 - raw[i * size] / 255] + [0] * 510 for i in range(150)]
        text = [1, 0] + [0] * 510
        encoder_sha = 'c' * 64
        extra = dict(synthetic_formula='image=[first red pixel/255,1-red/255,0...]; query=[1,0...]',
                     tokenization='not executed; synthetic query vector only')
    else:
        images, text, extra = _live_features(raw, query, progress, counters, stop_at)
        encoder_sha = CLIP_SHA
    features = dict(scope='long-video-global-features-v1', embedding_space='clip-global-projected-v1',
        preprocessing='rgb224-bicubic-centercrop-v1', source_id=source_id, video_sha256=source_sha,
        duration=300, query=query, encoder_sha256=encoder_sha, frame_times=frames['frame_times'],
        video_features=images, query_feature=text)
    from .long_video_index import score
    score(features)
    path = output / 'features.json'; _save(path, features)
    if studio_model._digest(source) != source_sha:
        raise ValueError('Original source changed during coarse extraction')
    studio_model._remaining(stop_at)
    confirmed = counters['image_batches_confirmed'] + counters['text_confirmed']
    result = dict(status='complete', features_path=str(path), features_sha256=studio_model._digest(path),
        frames_manifest_path=str(output / 'frames/manifest.json'),
        frames_manifest_sha256=studio_model._digest(output / 'frames/manifest.json'),
        synthetic_fixture=mode == 'synthetic', real_encoder_calls_confirmed=confirmed,
        real_model_calls=confirmed, real_model_call_scope='coarse encoder forwards; localizer calls separate',
        real_localizer_calls=0, encoder_requests=counters,
        resources=dict(total_seconds=time.monotonic()-began, cpu_threads=2),
        provenance=dict(source_sha256=source_sha, raw_sha256=frames['raw_sha256'],
            source_bindings=_source_bindings(), **extra))
    _save(output / 'result.json', result)
    return result


def retrieve(request, output, stop_at, mode):
    began = time.monotonic()
    output = _stage(output, stop_at, mode)
    if (not isinstance(request, dict) or set(request) != studio_model.FIELDS or
        request['backend'] != ('synthetic_long_window' if mode == 'synthetic' else 'moment_detr') or
        request['operation'] != 'initial' or request['fixture_scenario'] != 'normal' or request['fixture_delay'] != .2):
        raise ValueError('Exact initial long-window request required; no privileged fields or fixture injection')
    validation = dict(request, backend='synthetic' if mode == 'synthetic' else 'moment_detr')
    media, _ = studio_model._validate(validation)
    if mode == 'live':
        return studio_model.run_request(request, output, stop_at)
    if studio_model._digest(media) != request['video_sha256']:
        raise ValueError('Long-window derivative hash differs')
    duration, _ = studio_model._probe(media, stop_at)
    if abs(duration-request['duration']) > .15:
        raise ValueError('Long-window derivative duration differs')
    candidates = []
    if duration >= 30:
        candidates = [dict(start=20, end=30, score=.8),
                      dict(start=request['duration']-30, end=request['duration']-20, score=.7)]
    if not candidates:
        raise ValueError('Synthetic long-window fixture requires at least30seconds')
    prediction = {key: request[key] for key in ['query', 'duration', 'video_sha256', 'checkpoint_sha256', 'backend']}
    prediction.update(region=list(request['region']), candidates=candidates)
    if studio_model._digest(media) != request['video_sha256']:
        raise ValueError('Long-window derivative changed during retrieval')
    studio_model._remaining(stop_at)
    result = dict(status='complete', prediction=prediction,
        resources=dict(synthetic_fixture=True, total_seconds=time.monotonic()-began,
            actual_source_duration=duration, cpu_threads=2, cache_hit=False,
            video_encoding_requests=0, text_encoding_requests=0, localizer_calls=0,
            torch_intra_threads=None, torch_inter_threads=None),
        provenance=dict(original_media_sha256=request['video_sha256'], source_bindings=_source_bindings()),
        real_model_calls=0)
    _save(output / 'result.json', result)
    return result
