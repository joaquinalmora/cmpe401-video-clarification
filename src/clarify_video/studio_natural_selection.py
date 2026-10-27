"""Select the already fixed first fitting source; no redraw or quality scoring.

This module reads only fitting prediction metadata and the first original-audit
result object. It never opens annotation files, feature arrays or model weights.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
PARENT=ROOT/'outputs/intent-newton-main-20261026'
PARENT_SHA='16048df9992e2ced0b763aa6c4c97b8866b1636d6f25efe27ff500d02ae96e5e'
AUDIT=ROOT/'outputs/intent-audit-terminal-20261023T205108480574Z'
METHOD_SHA='e16553f25260c4a1aa7ec85b56168c64f11817982162386e71c4f515a27ba10e'
PREDICTION_SHA='7f5368ea58f8c2b77ed9acdd14d88ff2626ef47949d9aa5537dcfadd415c701d'
AGGREGATE_SHA='353f113744a8cf4f67962b6f7fd4fbef7372b53db656b86bada322772eae6e8d'
METHOD_FIELDS={'source_video_id','vid','qid','query','duration','shown','candidates','response'}


def permitted(value):
    path=Path(value)
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    path=path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation outputs only')
    return path


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):result.update(chunk)
    return result.hexdigest()


def strict(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    def nonfinite(value):raise ValueError('Nonfinite JSON value')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite)


def _first_row(stream):
    """Read one byte at a time and stop exactly at the first object's final brace."""
    header=bytearray();depth=0;quoted=False;escaped=False
    for _ in range(4096):
        byte=stream.read(1)
        if not byte:raise ValueError('Missing bounded top-level rows header')
        header.extend(byte);char=byte[0]
        if quoted:
            if escaped:escaped=False
            elif char==92:escaped=True
            elif char==34:quoted=False
        elif char==34:quoted=True
        elif char==123:depth+=1
        elif char==125:depth-=1
        elif char==91 and depth==1:
            if not re.search(rb'"rows"\s*:\s*\[$',header):raise ValueError('First array must be the top-level rows field')
            prefix=strict(bytes(header[:-1])+b'[]}')
            if set(prefix)!={'status','rows'} or prefix['status']!='complete':raise ValueError('Complete original aggregate header required')
            break
    else:raise ValueError('Original aggregate header exceeds4KB')
    row=bytearray();depth=0;quoted=False;escaped=False;started=False
    for _ in range(131072):
        byte=stream.read(1)
        if not byte:raise ValueError('Missing bounded first original result object')
        char=byte[0]
        if not started:
            if byte in b' \t\r\n':continue
            if char!=123:raise ValueError('First original result must be an object')
            started=True
        row.extend(byte)
        if quoted:
            if escaped:escaped=False
            elif char==92:escaped=True
            elif char==34:quoted=False
        elif char==34:quoted=True
        elif char==123:depth+=1
        elif char==125:
            depth-=1
            if depth==0:return strict(bytes(row))
    raise ValueError('First original result exceeds128KB')


def _window(value,duration):
    if not isinstance(value,list) or len(value)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in value) or not 0<=value[0]<value[1]<=duration:raise ValueError('Finite valid interval required')


def _pair(methods,source):
    rows=[item for item in methods.values() if item['source_video_id']==source]
    if len(rows)!=2:raise ValueError('Fixed first source must have exactly two intents; no redraw')
    a,b=rows
    if any(set(row)!=METHOD_FIELDS for row in rows) or any(a[k]!=b[k] for k in METHOD_FIELDS-{'response'}):raise ValueError('Exact paired prediction metadata required')
    if a['response']==b['response'] or any(row['response'] not in ['earlier','later','overlap'] for row in rows):raise ValueError('Two distinct historical categorical intents required')
    if not isinstance(a['query'],str) or not a['query'].strip() or a['source_video_id']!=a['vid'].rsplit('_',2)[0]:raise ValueError('First source/clip/query identity differs')
    duration=a['duration']
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or not 0<duration<=150:raise ValueError('Supported finite duration required')
    _window(a['shown'],duration)
    if len(a['candidates'])!=10:raise ValueError('Ten frozen original ranked proposals required')
    previous=1.
    for rank,candidate in enumerate(a['candidates'],1):
        if set(candidate)!={'start','end','score','rank'} or candidate['rank']!=rank:raise ValueError('Original candidate schema/ranking differs')
        _window([candidate['start'],candidate['end']],duration);score=candidate['score']
        if isinstance(score,bool) or not isinstance(score,(int,float)) or not math.isfinite(score) or not 0<=score<=previous:raise ValueError('Original scores must be finite and descending')
        previous=score
    if a['shown']!=[a['candidates'][0]['start'],a['candidates'][0]['end']]:raise ValueError('Original shown interval differs')
    return {key:a[key] for key in ['source_video_id','vid','qid','query','duration']}


def select_from(parent,expected_parent_sha,audit):
    parent=permitted(parent);audit=permitted(audit)
    manifest_path=permitted(parent/'manifest.json')
    if not re.fullmatch('[a-f0-9]{64}',expected_parent_sha) or digest(manifest_path)!=expected_parent_sha:raise ValueError('Exact parent manifest hash required')
    m=strict(manifest_path.read_bytes())
    if len(m['fit_sources'])!=70:raise ValueError('Existing70-source fitting cohort required')
    source=m['fit_sources'][0]
    methods_path=permitted(parent/'inputs/method-inputs.json');method_sha=m['input_sha256'][str(methods_path)]
    if digest(methods_path)!=method_sha:raise ValueError('Fitting method metadata hash differs')
    selection=_pair(strict(methods_path.read_bytes()),source)
    prediction_path=permitted(audit/'original/case-0000/prediction.json');aggregate_path=permitted(audit/'original/result.json')
    prediction_sha=m['parent_provenance_sha256'][str(prediction_path)];aggregate_sha=m['parent_provenance_sha256'][str(aggregate_path)]
    if digest(prediction_path)!=prediction_sha or digest(aggregate_path)!=aggregate_sha:raise ValueError('Exact original case0 provenance differs; no redraw')
    with aggregate_path.open('rb',buffering=0) as stream:row=_first_row(stream)
    prediction=strict(prediction_path.read_bytes())
    if set(prediction)!={'source_video_id','vid','qid','candidates'} or any(prediction[key]!=selection[key] or row[key]!=selection[key] for key in ['source_video_id','vid','qid']) or row['status']!='complete':raise ValueError('First original audit case must equal first fixed fitting source; no redraw')
    media=permitted(audit/'original/case-0000/video.mp4')
    if row['prediction_path']!=str(prediction_path) or row['prediction_sha256']!=prediction_sha or row['media_path']!=str(media):raise ValueError('Canonical original case0 prediction/media paths required')
    media_sha=digest(media);media_bytes=media.stat().st_size
    if media_sha!=row['media_sha256'] or media_bytes!=row['media_bytes'] or media_bytes<=0:raise ValueError('Original case0 media hash/byte count differs')
    return dict(scope='first-fixed-fitting-source-natural-demo',selection=selection,media_path=str(media),media_sha256=media_sha,media_bytes=media_bytes,
                provenance_sha256={str(manifest_path):expected_parent_sha,str(methods_path):method_sha,str(aggregate_path):aggregate_sha,str(prediction_path):prediction_sha},
                scripted_reply='later',annotation_targets_read=False,quality_scoring=False,no_redraw=True)


def select_demo():
    selected=select_from(PARENT,PARENT_SHA,AUDIT)
    if selected['selection']['source_video_id']!='ga8XMB5J-7o' or selected['provenance_sha256'][str(PARENT/'inputs/method-inputs.json')]!=METHOD_SHA or selected['provenance_sha256'][str(AUDIT/'original/result.json')]!=AGGREGATE_SHA or selected['provenance_sha256'][str(AUDIT/'original/case-0000/prediction.json')]!=PREDICTION_SHA:raise ValueError('Fixed prospective first-source identity/lineage differs; no redraw')
    return selected


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--fixture-parent',type=Path);parser.add_argument('--fixture-sha');parser.add_argument('--fixture-audit',type=Path)
    args=parser.parse_args();output=permitted(args.output)
    if output.exists():raise ValueError('Fresh descriptor output required')
    flags=[args.fixture_parent is not None,args.fixture_sha is not None,args.fixture_audit is not None]
    if any(flags):
        if not all(flags):raise ValueError('Complete synthetic fixture argument trio required')
        parent=permitted(args.fixture_parent);audit=permitted(args.fixture_audit)
        if strict(permitted(parent/'manifest.json').read_bytes())['synthetic'] is not True:raise ValueError('Fixture override requires an explicitly synthetic parent')
        selected=select_from(parent,args.fixture_sha,audit)
    else:selected=select_demo()
    with output.open('x') as stream:json.dump(selected,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps(selected,indent=2,allow_nan=False))


if __name__=='__main__':main()
