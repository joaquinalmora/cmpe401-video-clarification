"""Normalize the fixed70 fitting media bindings without decoding closed rows."""
import argparse
import json
from pathlib import Path
import sys

if __package__ in [None,'']:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from clarify_video.studio_natural_selection import PARENT,PARENT_SHA,AUDIT,AGGREGATE_SHA,METHOD_SHA,permitted,digest,strict,_pair

ROOT=Path(__file__).resolve().parents[2]
AUDIT_SHA='199d983da683cf0d498e4ed574185b844bd62e428d72bf50535cff0373ca4dd1'
FREEZE=ROOT/'outputs/intent-audit-scoped-freeze-20261023/freeze.json'
FREEZE_SHA='0fd1baa1e916f80ed3e22031d2100c49470a2a08ee78edd94a7ae45b0fe7c906'
FIELDS={'source_video_id','vid','qid','query','duration','split','media_url'}


def write(path,value):
    with path.open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def _decode(index,raw):
    try:return strict(raw)
    except (ValueError,UnicodeDecodeError):raise ValueError(f'Selected JSON invalid at row index {index}') from None


def selected_rows(stream,indices,decoder=_decode):
    """Decode only selected rows. Every read is one byte; skipped bytes are not kept.

    A caller may instrument the decoder to verify this information boundary.
    Parsing ends at the final selected object's brace, without reading its tail.
    """
    indices=set(indices)
    if not indices or any(type(i) is not int or not 0<=i<197 for i in indices):raise ValueError('Bounded selected row indices required')
    header=bytearray();quoted=False;escaped=False;depth=0
    for _ in range(4096):
        byte=stream.read(1)
        if not byte:raise ValueError('Missing bounded rows header')
        header.extend(byte);char=byte[0]
        if quoted:
            if escaped:escaped=False
            elif char==92:escaped=True
            elif char==34:quoted=False
        elif char==34:quoted=True
        elif char==123:depth+=1
        elif char==125:depth-=1
        elif char==91 and depth==1:
            import re
            if not re.search(rb'"rows"\s*:\s*\[$',header):raise ValueError('First array must be top-level rows')
            prefix=strict(bytes(header[:-1])+b'[]}')
            if set(prefix)!={'status','rows'} or prefix['status']!='complete':raise ValueError('Complete aggregate header required')
            break
    else:raise ValueError('Aggregate header exceeds4KB')
    for index in range(max(indices)+1):
        # Whitespace/comma outside row objects is structural, not semantic data.
        delimiter=b'{' if index==0 else b','
        for _ in range(4096):
            byte=stream.read(1)
            if not byte:raise ValueError(f'Aggregate truncated before row index {index}')
            if byte not in b' \t\r\n':break
        else:raise ValueError(f'Aggregate separator exceeds4KB at row index {index}')
        if byte!=delimiter:raise ValueError(f'Aggregate separator differs at row index {index}')
        if index:
            for _ in range(4096):
                byte=stream.read(1)
                if not byte:raise ValueError(f'Aggregate truncated before row index {index}')
                if byte not in b' \t\r\n':break
            else:raise ValueError(f'Aggregate separator exceeds4KB at row index {index}')
            if byte!=b'{':raise ValueError(f'Object required at row index {index}')
        chosen=index in indices;raw=bytearray(b'{') if chosen else None;stack=[123];quoted=False;escaped=False
        for _ in range(131071):
            byte=stream.read(1)
            if not byte:raise ValueError(f'Aggregate truncated inside row index {index}')
            if chosen:raw.extend(byte)
            char=byte[0]
            if quoted:
                if escaped:escaped=False
                elif char==92:escaped=True
                elif char==34:quoted=False
            elif char==34:quoted=True
            elif char in [123,91]:stack.append(char)
            elif char in [125,93]:
                if not stack or stack.pop()!={125:123,93:91}[char]:raise ValueError(f'Container mismatch at row index {index}')
                if not stack:break
        else:raise ValueError(f'Aggregate object exceeds128KB at row index {index}')
        if chosen:yield index,decoder(index,bytes(raw))


def normalize_from(output,parent,parent_sha,audit,audit_sha,freeze,freeze_sha,synthetic=False):
    output=permitted(output);parent=permitted(parent);audit=permitted(audit);freeze=permitted(freeze)
    if output.exists():raise ValueError('Fresh normalization directory required')
    if not synthetic and (parent!=PARENT or parent_sha!=PARENT_SHA or audit!=AUDIT or audit_sha!=AUDIT_SHA or freeze!=FREEZE or freeze_sha!=FREEZE_SHA):raise ValueError('Production requires the fixed lineage; overrides are synthetic-only')
    paths={permitted(parent/'manifest.json'):parent_sha,permitted(audit/'manifest.json'):audit_sha,freeze:freeze_sha}
    for path,expected in paths.items():
        if digest(path)!=expected:raise ValueError('Frozen metadata hash differs')
    m=strict((parent/'manifest.json').read_bytes());a=strict((audit/'manifest.json').read_bytes());f=strict(freeze.read_bytes())
    if synthetic and any(item.get('synthetic') is not True for item in [m,a,f]):raise ValueError('Fixture overrides require explicitly synthetic metadata')
    if a['freeze_path']!=str(freeze) or a['freeze_sha256']!=freeze_sha:raise ValueError('Audit freeze lineage differs')
    sources=m['fit_sources']
    if len(sources)!=70 or len(set(sources))!=70:raise ValueError('Exactly70 unique fixed fitting sources required')
    methods_path=permitted(parent/'inputs/method-inputs.json');methods_sha=m['input_sha256'][str(methods_path)]
    if digest(methods_path)!=methods_sha:raise ValueError('Fitting method metadata hash differs')
    methods=strict(methods_path.read_bytes())
    if len(methods)!=140 or {row['source_video_id'] for row in methods.values()}!=set(sources):raise ValueError('Exact140 fit-only method rows required')
    selections={source:_pair(methods,source) for source in sources}
    plan=f['rows']
    if len(plan)!=197 or any(set(row)!=FIELDS for row in plan) or sum(row['split']=='train' for row in plan)!=145 or sum(row['split']=='development' for row in plan)!=52:raise ValueError('Exact target-free197-row frozen plan required')
    chosen={}
    for index,row in enumerate(plan):
        source=row['source_video_id']
        if source not in selections:continue
        if source in chosen or row['split']!='train' or any(row[key]!=value for key,value in selections[source].items()):raise ValueError('Fitting source/clip/query/plan identity differs')
        chosen[source]=index
    if set(chosen)!=set(sources):raise ValueError('Full70-source plan join required; no redraw')
    aggregate=permitted(audit/'original/result.json');expected_aggregate=m['parent_provenance_sha256'][str(aggregate)]
    if not synthetic and (methods_sha!=METHOD_SHA or expected_aggregate!=AGGREGATE_SHA):raise ValueError('Fixed production method/aggregate lineage differs')
    metadata={str(path):sha for path,sha in paths.items()}|{str(methods_path):methods_sha}
    output.mkdir(parents=True)
    lock=dict(scope='fit70-selected-index-lock-before-aggregate-read',fit_sources=sources,selected_indices=sorted(chosen.values()),source_to_index=chosen,selection=[selections[source] for source in sources],metadata_sha256=metadata,aggregate_path=str(aggregate),expected_aggregate_sha256=expected_aggregate)
    write(output/'selected-index-lock.json',lock);write(output/'selected-index-lock-freeze.json',dict(sha256=digest(output/'selected-index-lock.json')))
    if not 0<aggregate.stat().st_size<=20_000_000 or digest(aggregate)!=expected_aggregate:raise ValueError('Bounded original aggregate hash differs')
    by_index={index:source for source,index in chosen.items()};normalized={};inputs=dict(metadata);inputs[str(aggregate)]=expected_aggregate;decoded=[]
    with aggregate.open('rb',buffering=0) as stream:
        for index,row in selected_rows(stream,chosen.values()):
            decoded.append(index);source=by_index[index];selection=selections[source];case=audit/'original'/f'case-{index:04}'
            prediction_path=permitted(case/'prediction.json');media_path=permitted(case/'video.mp4')
            expected_prediction=m['parent_provenance_sha256'][str(prediction_path)]
            if any(row[key]!=selection[key] for key in ['source_video_id','vid','qid']) or row['status']!='complete' or row['prediction_path']!=str(prediction_path) or row['prediction_sha256']!=expected_prediction or row['media_path']!=str(media_path):raise ValueError(f'Original identity/path binding differs at row index {index}')
            if digest(prediction_path)!=expected_prediction:raise ValueError(f'Prediction hash differs at row index {index}')
            prediction=strict(prediction_path.read_bytes())
            if set(prediction)!={'source_video_id','vid','qid','candidates'} or any(prediction[key]!=selection[key] for key in ['source_video_id','vid','qid']) or prediction!=row['prediction']:raise ValueError(f'Prediction identity/content differs at row index {index}')
            size=media_path.stat().st_size
            if not 0<size<=100_000_000 or size!=row['media_bytes'] or digest(media_path)!=row['media_sha256']:raise ValueError(f'Media hash/bytes differ at row index {index}')
            inputs[str(prediction_path)]=expected_prediction;inputs[str(media_path)]=row['media_sha256']
            normalized[source]=dict(selection,case_index=index,media_path=str(media_path),media_sha256=row['media_sha256'],media_bytes=size,prediction_path=str(prediction_path),prediction_sha256=expected_prediction)
    if len(normalized)!=70 or decoded!=sorted(chosen.values()):raise ValueError('Incomplete fixed cohort; no redraw')
    if digest(aggregate)!=expected_aggregate or digest(output/'selected-index-lock.json')!=strict((output/'selected-index-lock-freeze.json').read_bytes())['sha256']:raise ValueError('Aggregate or selection changed during normalization')
    result=dict(status='complete',scope='fixed-fit70-media-provenance-v1',synthetic=synthetic,rows=[normalized[source] for source in sources],selected_indices=sorted(chosen.values()),decoded_row_indices=decoded,input_sha256=inputs,selected_index_lock_sha256=digest(output/'selected-index-lock.json'),annotation_targets_read=False,quality_scoring=False,no_redraw=True,model_calls=0,skipped_rows_semantically_decoded=0)
    write(output/'manifest.json',result);write(output/'manifest-freeze.json',dict(sha256=digest(output/'manifest.json')))
    return result


def normalize_fixed(output):
    # Fixed production constants are authority; fixture CLI cannot replace them.
    return normalize_from(output,PARENT,PARENT_SHA,AUDIT,AUDIT_SHA,FREEZE,FREEZE_SHA)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path)
    for key in ['parent','audit','freeze']:
        p.add_argument('--fixture-'+key,type=Path);p.add_argument('--fixture-'+key+'-sha')
    args=p.parse_args();values=[getattr(args,'fixture_'+key) for key in ['parent','audit','freeze']];hashes=[getattr(args,'fixture_'+key+'_sha') for key in ['parent','audit','freeze']]
    if any(value is not None for value in values+hashes):
        if any(value is None for value in values+hashes):raise ValueError('Complete synthetic fixture graph required')
        result=normalize_from(args.output,values[0],hashes[0],values[1],hashes[1],values[2],hashes[2],synthetic=True)
    else:result=normalize_fixed(args.output)
    print(json.dumps(dict(status=result['status'],sources=len(result['rows']),decoded_rows=len(result['decoded_row_indices']),annotation_targets_read=False,quality_scoring=False),indent=2))


if __name__=='__main__':main()
