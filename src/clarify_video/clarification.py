"""Build assistant-drafted examples for a separate human validation exercise."""
import copy
import functools
import hashlib
import http.server
import json
import math
import random
import shutil
import subprocess
from pathlib import Path

from .data import ROOT, write_json
from .review import MediaHandler


def validate_drafts(spec, allowed_rows):
    if spec['source_partition'] != 'official_train_only':
        raise ValueError('Drafts must use the authorized training pool')
    sources = {row['qid']: row for row in allowed_rows}
    seen = set()
    for case in spec['cases']:
        if case['id'] in seen:
            raise ValueError('Duplicate case ID')
        seen.add(case['id'])
        role = case.get('role', 'review')
        if role not in ['practice', 'review']:
            raise ValueError('Unknown case role')
        if 'search_goal' in case and case['search_goal'] not in ['one', 'all']:
            raise ValueError('Unknown search goal')
        if role == 'practice' and (not case.get('practice_explanation', '').strip() or 'search_goal' not in case):
            raise ValueError('Practice requires a goal and explanation')
        source = sources.get(case['source_qid'])
        if source is None or any(case[k] != source[k] for k in ['vid', 'source_video_id', 'duration']):
            raise ValueError('Case source does not match the training manifest')
        if case['label_source'] != 'assistant_draft' or case['human_verified'] is not False:
            raise ValueError('Drafts must not claim human verification')
        if case['draft_target'] not in ['A', 'B', 'both'] or case['draft_category'] not in ['ambiguous', 'clear', 'all_matches']:
            raise ValueError('Invalid draft hypothesis')
        if not all(isinstance(case[k], str) and case[k].strip() for k in ['request', 'question', 'intent']):
            raise ValueError('Draft prompts cannot be empty')
        if [c['id'] for c in case['choices']] != ['A', 'B']:
            raise ValueError('Each example requires distinct A and B choices')
        for choice in case['choices']:
            start, end = choice['start'], choice['end']
            if not all(math.isfinite(v) for v in [start, end]) or not 0 <= start < end <= case['duration']:
                raise ValueError('Invalid preview interval')
        a, b = case['choices']
        if max(a['start'], b['start']) < min(a['end'], b['end']):
            raise ValueError('Choices must be temporally distinct')
    if not seen:
        raise ValueError('Review set cannot be empty')


def review_payload(spec):
    revision = hashlib.sha256(json.dumps(spec, sort_keys=True, allow_nan=False).encode()).hexdigest()
    cases = copy.deepcopy(spec['cases'])
    for case in cases:
        for key in ['draft_category', 'draft_target', 'human_verified', 'label_source']:
            case.pop(key)
    practice = [c for c in cases if c.get('role') == 'practice']
    reviews = [c for c in cases if c.get('role') != 'practice']
    random.Random(401).shuffle(reviews)
    cases = practice + reviews
    return {'schema_version': 1, 'set_id': spec['set_id'], 'revision': revision,
            'selection': spec.get('selection', ''), 'cases': cases}


def clarification_paths(set_name='draft-v1'):
    if set_name not in ['draft-v1', 'retry-v2']:
        raise ValueError('Unknown clarification set')
    destination = 'clarification' if set_name == 'draft-v1' else 'clarification-retry-v2'
    return ROOT / f'protocols/clarification-{set_name}.json', ROOT / 'outputs' / destination


def build_clarification(set_name='draft-v1'):
    protocol, dest = clarification_paths(set_name)
    spec = json.loads(protocol.read_text())
    source = json.loads((ROOT / 'reports/cpu-adaptation-v1/manifest.json').read_text())
    validate_drafts(spec, source['train'])
    payload = review_payload(spec)
    dest.mkdir(parents=True, exist_ok=True)
    for path in (ROOT / 'web/clarification').iterdir():
        if path.is_file():
            shutil.copy2(path, dest / path.name)
    shutil.copy2(ROOT / 'web/style.css', dest / 'base.css')
    for case in payload['cases']:
        video = ROOT / 'data/videos' / (case['vid'] + '.mp4')
        if not video.is_file():
            raise ValueError(f'Missing video: {case["vid"]}')
        link = dest / 'media' / video.name
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.exists():
            link.symlink_to(Path('../../../data/videos') / video.name)
        case['media_url'] = 'media/' + video.name
        for choice in case['choices']:
            # Revision-specific thumbnails cannot silently survive interval edits.
            thumb = f'thumbs/{payload["revision"][:12]}-{case["id"]}-{choice["id"]}.jpg'
            output = dest / thumb
            output.parent.mkdir(parents=True, exist_ok=True)
            if not output.exists():
                subprocess.run(['ffmpeg', '-v', 'error', '-ss', str((choice['start'] + choice['end']) / 2),
                                '-i', str(video), '-frames:v', '1', '-vf', 'scale=480:-2',
                                '-q:v', '4', '-y', str(output)], check=True)
            choice['thumbnail_url'] = thumb
    write_json(dest / 'data.json', payload)
    return dest


def serve_clarification(port=4012, set_name='draft-v1'):
    _, dest = clarification_paths(set_name)
    if not (dest / 'data.json').exists():
        raise RuntimeError('Run build-clarification first')
    handler = functools.partial(MediaHandler, directory=str(dest))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', port), handler)
    print(f'Clarification review: http://127.0.0.1:{port}', flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
