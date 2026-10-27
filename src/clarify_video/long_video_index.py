"""Mean global CLIP cosine relevance from recorded, target-free features.

This scores provided vectors; it never extracts features or loads an encoder.
Token-level localizer text features are a different, rejected representation.
"""
import hashlib
import math
from .long_video import RECIPE, _fields, _hash, _number, _sha


def score(features):
    _fields(features, {'scope', 'embedding_space', 'preprocessing', 'source_id', 'video_sha256',
                       'duration', 'query', 'encoder_sha256', 'frame_times', 'video_features', 'query_feature'})
    if (features['scope'] != 'long-video-global-features-v1' or
        features['embedding_space'] != 'clip-global-projected-v1' or
        features['preprocessing'] != 'rgb224-bicubic-centercrop-v1'):
        raise ValueError('Explicit projected global CLIP space and preprocessing required')
    duration = _number(features['duration'])
    if not 150 < duration <= 300:
        raise ValueError('Initial feature scope is (150,300] seconds')
    for key, limit in [('source_id',200), ('query',500)]:
        if not isinstance(features[key], str) or not features[key].strip() or len(features[key]) > limit:
            raise ValueError('Nonempty bounded source identity and query required')
    for key in ['video_sha256', 'encoder_sha256']:
        _sha(features[key])
    times = features['frame_times']
    expected = list(range(0, math.ceil(duration), 2))
    if not isinstance(times, list) or len(times) != len(expected):
        raise ValueError('Complete zero-anchored two-second frame grid required')
    for value in times:
        _number(value)
    if times != expected:
        raise ValueError('Shifted/missing frame grid is not the frozen recipe')
    frames = features['video_features']
    if not isinstance(frames, list) or len(frames) != len(times):
        raise ValueError('One global image embedding per frame time required')

    def normalized(vector):
        if not isinstance(vector, list) or len(vector) != 512:
            raise ValueError('One projected 512-dimensional global embedding required')
        values = [_number(x) for x in vector]
        norm = math.hypot(*values)
        if not math.isfinite(norm) or norm <= 0:
            raise ValueError('Finite nonzero feature norm required')
        return [x / norm for x in values]

    text = normalized(features['query_feature'])
    cosines = [math.fsum(a * b for a, b in zip(normalized(frame), text)) for frame in frames]
    entries, counts, start = [], [], 0
    while True:
        end = min(start + 150, duration)
        selected = [cosine for time, cosine in zip(times, cosines) if start <= time < end]
        counts.append(len(selected))
        entries.append(dict(window_id=len(entries), relevance=math.fsum(selected) / len(selected)))
        if end == duration:
            break
        start += 120
    index = dict(scope='long-video-coarse-relevance-v1', source_id=features['source_id'],
                 video_sha256=features['video_sha256'], duration=duration,
                 query_sha256=hashlib.sha256(features['query'].encode()).hexdigest(),
                 encoder_sha256=features['encoder_sha256'], recipe=RECIPE, entries=entries)
    return dict(scope='long-video-scored-global-index-v1', index=index,
                canonical_feature_record_sha256=_hash(features), frame_cosines=cosines,
                window_frame_counts=counts, aggregation='arithmetic mean of normalized global frame/text cosines',
                real_model_calls=0, real_encoder_calls=0,
                claim='Recorded-feature scoring only; declared provenance is not verified encoder extraction')
