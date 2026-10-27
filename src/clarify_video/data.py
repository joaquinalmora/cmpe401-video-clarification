"""Pinned assets, explicit sampling, bounded downloads."""
import hashlib
import json
import random
import shutil
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
SOURCE_REV = 'b7e553ac3b0c898ee6b85e03ee507c064eab89ca'
MIRROR_REV = '085b603a6b9fdf3db7508398614307c24ba5600d'
CLIP_SHA = '40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af'
MIRROR = 'ayushsdev/qvhighlights-videos'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    tmp.replace(path)


def download(url, destination, limit, expected_sha=None):
    destination = Path(destination)
    if destination.exists():
        if expected_sha and digest(destination) != expected_sha:
            raise ValueError(f'Checksum mismatch: {destination}')
        if not 0 < destination.stat().st_size <= limit:
            raise ValueError(f'Invalid cached download size: {destination}')
        return destination.stat().st_size
    destination.parent.mkdir(parents=True,exist_ok=True)
    partial = destination.with_suffix(destination.suffix+'.partial')
    try:
        with requests.get(url, stream=True, timeout=(15,60)) as response:
            response.raise_for_status()
            if int(response.headers.get('Content-Length','0')) > limit:
                raise ValueError('Download exceeds the size limit')
            size = 0
            with partial.open('wb') as stream:
                for chunk in response.iter_content(1024*1024):
                    size += len(chunk)
                    if size > limit:
                        raise ValueError('Download exceeds the size limit')
                    stream.write(chunk)
        if expected_sha and digest(partial) != expected_sha:
            raise ValueError('Downloaded checksum mismatch')
        if not size:
            raise ValueError('Empty download')
        partial.replace(destination)
        return size
    finally:
        partial.unlink(missing_ok=True)


def source_video_id(vid):
    return vid.rsplit('_',2)[0]


def choose_sample(rows, count, seed, excluded_sources=()):
    if count <= 0:
        raise ValueError('Count must be positive')
    groups = {}
    for row in sorted(rows,key=lambda r:(r['vid'],r['qid'])):
        source = source_video_id(row['vid'])
        if source not in excluded_sources and 0 < row['duration'] <= 150:
            groups.setdefault(source,[]).append(row)
    keys = sorted(groups)
    if count > len(keys):
        raise ValueError(f'Only {len(keys)} eligible source videos, requested {count}')
    rng = random.Random(seed)
    return [rng.choice(groups[key]) for key in rng.sample(keys,count)]


def bootstrap(reuse=None):
    tree = json.loads((ROOT/'provenance/moment_detr_tree.json').read_text())
    for entry in tree['tree']:
        p = entry['path']
        if entry['type'] != 'blob':
            continue
        wanted = p.endswith('.py') or p in ['LICENSE','data/LICENSE',
            'run_on_video/clip/bpe_simple_vocab_16e6.txt.gz',
            'run_on_video/moment_detr_ckpt/model_best.ckpt',
            'data/highlight_train_release.jsonl','data/highlight_val_release.jsonl']
        if not wanted:
            continue
        dest = ROOT/'vendor/moment_detr'/p
        cached = Path(reuse)/'video_source'/p if reuse else None
        if not dest.exists() and cached and cached.exists():
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(cached,dest)
        if entry['size'] == 0:
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.touch(exist_ok=True)
        else:
            download(f'https://raw.githubusercontent.com/jayleicn/moment_detr/{SOURCE_REV}/{p}',dest,entry['size'])
        content=dest.read_bytes()
        if hashlib.sha1(f'blob {len(content)}\0'.encode()+content).hexdigest()!=entry['sha']:
            raise ValueError(f'Git blob mismatch: {p}')
    clip = ROOT/'.cache/ViT-B-32.pt'
    if not clip.exists() and reuse and (Path(reuse)/'ViT-B-32.pt').exists():
        clip.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(Path(reuse)/'ViT-B-32.pt',clip)
    download(f'https://openaipublic.azureedge.net/clip/models/{CLIP_SHA}/ViT-B-32.pt',clip,400_000_000,CLIP_SHA)


def prepare(count=30, seed=401):
    annotations = ROOT/'vendor/moment_detr/data/highlight_val_release.jsonl'
    rows = [json.loads(line) for line in annotations.read_text().splitlines()]
    sample = choose_sample(rows,count,seed,excluded_sources={'RoripwjYFp8'})
    mirror = json.loads((ROOT/'provenance/video_mirror.json').read_text())
    files = {Path(r['rfilename']).name:r['rfilename'] for r in mirror['siblings']}
    for row in sample:
        row['source_video_id']=source_video_id(row['vid'])
        row['mirror_path']=files.get(row['vid']+'.mp4')
    manifest={'schema_version':1,'split':'official_validation','seed':seed,'count':count,
              'selection':'Uniform sample of source-video groups, then one query per group. Excludes prior pizza demo source. Selected before inference; no replacement for failures.',
              'annotation_revision':SOURCE_REV,'mirror_repo':MIRROR,'mirror_revision':MIRROR_REV,'queries':sample}
    write_json(ROOT/'data/pilot_manifest.json',manifest)
    return manifest


def fetch_videos():
    manifest=json.loads((ROOT/'data/pilot_manifest.json').read_text())
    log=[]
    used=0
    for row in manifest['queries']:
        dest=ROOT/'data/videos'/f'{row["vid"]}.mp4'
        record={'qid':row['qid'],'vid':row['vid'],'source_path':row['mirror_path']}
        try:
            if not row['mirror_path']:
                raise ValueError('Selected clip absent from the pinned mirror')
            remaining=750_000_000-used
            if remaining<=0:
                raise ValueError('Pilot video budget exhausted')
            size=download(f'https://huggingface.co/datasets/{MIRROR}/resolve/{MIRROR_REV}/{row["mirror_path"]}',dest,min(45_000_000,remaining))
            used+=size
            record.update(status='ready',bytes=size,sha256=digest(dest))
        except (OSError, ValueError, requests.RequestException) as exc:
            record.update(status='failed',error=str(exc))
        log.append(record)
        print(f'{len(log)}/{len(manifest["queries"])} {record["status"]} {row["vid"]}',flush=True)
        write_json(ROOT/'data/downloads.json',log)
    return log
