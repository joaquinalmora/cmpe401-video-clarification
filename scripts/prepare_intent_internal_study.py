"""Metadata-only normalization for the fixed94-source internal TRAIN study.

Preparation validates/copies frozen evidence; it never fits, predicts or scores
quality and never creates a source freeze or execution activation.
"""
import argparse
import math
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import digest,load_json,write_json
from clarify_video.feedback_protocol import relation,valid_window
from clarify_video.intent_diagnostic_analysis import validate_inputs
from clarify_video.intent_internal_analysis import split_sources,validate_methods

TOP=ROOT/'outputs/intent-candidate-headroom-main-20261025'
TEACHER=ROOT/'outputs/intent-span-capacity-main-20261025'
AUDIT=ROOT/'outputs/intent-audit-terminal-20261023T205108480574Z'
PROJECTION=ROOT/'outputs/clip-fallback-replication-20261015/text-projection.npy'
PROJECTION_SHA='c17206334739eff3138ddeee884b0478fd70b7f744a0f9395d3d5bdb140400d9'
INPUT_NAMES=['method-inputs.json','fit-supervision.json','holdout-method-inputs.json',
             'holdout-supervision.json','crop-controls.json','split.json']


def fresh_output(output):
    output=Path(output).resolve()
    if not output.is_relative_to(ROOT/'outputs') or 'Confidential' in output.parts:
        raise ValueError('Prepared inputs must stay in implementation outputs')
    if output.exists():raise ValueError('Fresh prepared output required; do not overwrite evidence')
    return output


def bind(bindings,path,expected=None):
    path=Path(path).resolve()
    if not path.is_relative_to(ROOT) or 'Confidential' in path.parts:
        raise ValueError('Only named implementation provenance allowed')
    actual=digest(path)
    if expected is not None and actual!=expected:raise ValueError('Frozen input/provenance differs: '+str(path))
    bindings[str(path)]=actual
    return actual


def completed_run(folder,bindings):
    manifest_path=folder/'manifest.json';freeze_path=folder/'source-freeze.json'
    freeze=load_json(freeze_path)
    bind(bindings,manifest_path,freeze['manifest_sha256']);bind(bindings,freeze_path)
    ending_path=folder/'ending.json';bind(bindings,ending_path);ending=load_json(ending_path)
    if ending['status']!='complete':raise ValueError('Completed frozen parent required')
    return load_json(manifest_path),ending


def teacher_metadata(folder,bindings,synthetic):
    folder=Path(folder).resolve()
    if not folder.is_relative_to(ROOT/'outputs') or 'Confidential' in folder.parts:
        raise ValueError('Named synthetic/real implementation teacher required')
    manifest,ending=completed_run(folder,bindings)
    if (manifest['scope']!='video-intent-span-capacity-v1' or manifest['stage']!='capacity'
            or manifest['synthetic'] is not synthetic or len(manifest['source_order'])!=4):
        raise ValueError('Correct completed four-source teacher scope required')
    inputs_path=folder/'method-inputs.json';labels_path=folder/'training-supervision.json'
    bind(bindings,inputs_path,manifest['input_sha256'][str(inputs_path)])
    bind(bindings,labels_path,manifest['input_sha256'][str(labels_path)])
    inputs,labels=load_json(inputs_path),load_json(labels_path)
    validate_inputs(inputs,labels);validate_methods(inputs,manifest['source_order'])
    result_path=folder/'experiment/result.json';bind(bindings,result_path,ending['result_sha256'])
    result=load_json(result_path)
    if result['status']!='complete' or result['epochs']!=200 or result['seed']!=701:
        raise ValueError('Frozen finalepoch200 teacher required')
    checkpoint=folder/'experiment/feedback-final.pt'
    checkpoint_sha=bind(bindings,checkpoint,result['artifact_sha256']['feedback-final.pt'])
    return manifest,inputs,labels,checkpoint,checkpoint_sha


def validate_values(inputs,fit_labels,hold_inputs,hold_labels,crops,sources,forced,split):
    expected_split=split_sources(sources,forced)
    if split!=expected_split:raise ValueError('Fixed hash split changed; no redraw')
    groups=validate_methods(inputs,sources)
    fit_ids={i for i,item in inputs.items() if item['source_video_id'] in split['fit']}
    hold_ids=set(inputs)-fit_ids
    if set(fit_labels)!=fit_ids or set(hold_labels)!=hold_ids or set(hold_inputs)!=hold_ids:
        raise ValueError('Exact140fit/48holdout episode membership required')
    if len(fit_labels)!=140 or len(hold_labels)!=48 or any(hold_inputs[i]!=inputs[i] for i in hold_ids):
        raise ValueError('Separate fixed holdout methods/labels differ')
    labels={**fit_labels,**hold_labels}
    validate_inputs(inputs,labels,source_count=94)
    if len(groups)!=94 or set(crops)!=set(inputs):raise ValueError('Complete188paired methods and crop controls required')
    for episode,selected in crops.items():
        if set(selected)!={'start','end','score'} or not math.isfinite(selected['score']):
            raise ValueError('Target-free finite crop selection required')
        valid_window([selected['start'],selected['end']],inputs[episode]['duration'])


def finish(output,inputs,labels,crops,sources,forced,rows,checkpoint,checkpoint_sha,projection,projection_sha,provenance,screening,synthetic,scenario):
    split=split_sources(sources,forced)
    fit_labels={i:label for i,label in labels.items() if label['source_video_id'] in split['fit']}
    hold_labels={i:label for i,label in labels.items() if label['source_video_id'] in split['holdout']}
    hold_inputs={i:item for i,item in inputs.items() if i in hold_labels}
    validate_values(inputs,fit_labels,hold_inputs,hold_labels,crops,sources,forced,split)
    if len(rows)!=94 or len({r['source_video_id'] for r in rows})!=94 or len({r['cache_path'] for r in rows})!=94:
        raise ValueError('All94 unique source/cache descriptors required')
    folder=output/'inputs';folder.mkdir()
    for name,value in zip(INPUT_NAMES,[inputs,fit_labels,hold_inputs,hold_labels,crops,split]):write_json(folder/name,value)
    leaves={str(folder/name):digest(folder/name) for name in INPUT_NAMES}
    leaves.update({row['cache_path']:row['cache_sha256'] for row in rows})
    leaves.update({str(checkpoint):checkpoint_sha,str(projection):projection_sha})
    descriptor=dict(synthetic=synthetic,scenario=scenario,source_order=sources,representation_sources=forced,
                    split=split,cache_rows=rows,representation_path=str(checkpoint),representation_sha256=checkpoint_sha,
                    projection_path=str(projection),projection_sha256=projection_sha,
                    parent_provenance_sha256=provenance,screening=screening,input_sha256=leaves)
    write_json(output/'preparation.json',descriptor)
    return descriptor


def prepare_inputs(output):
    output=fresh_output(output);provenance={}
    top,ending=completed_run(TOP,provenance)
    if top['synthetic'] or top['source_count']!=94 or not top['confirmation_outcomes_closed']:
        raise ValueError('Frozen94source real TRAIN derivative required')
    methods_path=TOP/'method-inputs.json';labels_path=TOP/'training-supervision.json'
    bind(provenance,methods_path,top['input_sha256'][str(methods_path)])
    bind(provenance,labels_path,top['input_sha256'][str(labels_path)])
    inputs,labels=load_json(methods_path),load_json(labels_path);sources=top['source_order']
    validate_inputs(inputs,labels,source_count=94);validate_methods(inputs,sources)
    teacher,t_inputs,t_labels,checkpoint,checkpoint_sha=teacher_metadata(TEACHER,provenance,False)
    if not set(teacher['source_order'])<=set(sources) or any(inputs[i]!=item or labels[i]!=t_labels[i] for i,item in t_inputs.items()):
        raise ValueError('Four representation sources must exactly match frozen TRAIN cohort')
    audit_ending_path=AUDIT/'ending.json';audit_manifest_path=AUDIT/'manifest.json'
    bind(provenance,audit_ending_path);bind(provenance,audit_manifest_path)
    audit_ending=load_json(audit_ending_path);audit_manifest=load_json(audit_manifest_path)
    if audit_ending['status']!='complete' or not audit_ending['confirmation_outcomes_closed']:
        raise ValueError('Completed original audit with sealed confirmation required')
    original_path=AUDIT/'original/result.json';crop_path=AUDIT/'crop/result.json';controls_path=AUDIT/'controls.json'
    for path in [original_path,crop_path,controls_path]:bind(provenance,path,audit_ending['artifact_sha256'][str(path)])
    selected=set(sources)
    # Mixed inventories are parsed only to extract the already selected TRAIN provenance.
    originals=[row for row in load_json(original_path)['rows'] if row['source_video_id'] in selected]
    metadata=[row for row in audit_manifest['rows'] if row['source_video_id'] in selected]
    if len(originals)!=94 or len(metadata)!=94:raise ValueError('Original TRAIN provenance missing; no replacement')
    by_source={row['source_video_id']:row for row in originals};meta={row['source_video_id']:row for row in metadata}
    rows=[]
    for source in sources:
        item=next(v for v in inputs.values() if v['source_video_id']==source);original=by_source[source];identity=meta[source]
        if identity['split']!='train' or any(identity[k]!=item[k] for k in ['source_video_id','vid','qid','query','duration']):
            raise ValueError('TRAIN source/clip/query/duration provenance differs')
        if original['status']!='complete' or any(original[k]!=item[k] for k in ['source_video_id','vid','qid']):
            raise ValueError('Original prediction identity differs')
        cache=Path(original['cache_path']).resolve();prediction_path=Path(original['prediction_path']).resolve()
        if (cache.parent!=prediction_path.parent or cache.parent.parent!=AUDIT/'original' or cache.name!='features.npz'
                or prediction_path.name!='prediction.json' or not cache.parent.name.startswith('case-') or not cache.parent.name[5:].isdigit()):
            raise ValueError('Individual selected TRAIN cache/prediction paths required')
        bind(provenance,cache,original['cache_sha256']);bind(provenance,prediction_path,original['prediction_sha256'])
        prediction=load_json(prediction_path)
        if (set(prediction)!={'source_video_id','vid','qid','candidates'} or prediction!=original['prediction']
                or prediction['candidates']!=item['candidates'] or any(prediction[k]!=item[k] for k in ['source_video_id','vid','qid'])):
            raise ValueError('Frozen target-free prediction differs')
        rows.append({**{k:item[k] for k in ['source_video_id','vid','qid','query','duration']},
                     'cache_path':str(cache),'cache_sha256':original['cache_sha256'],'frames':original['frames'],'tokens':original['tokens']})
    crop_rows=[row for row in load_json(crop_path)['rows'] if row['episode'] in inputs]
    if len(crop_rows)!=188 or len({r['episode'] for r in crop_rows})!=188:raise ValueError('Complete TRAIN crop provenance required')
    controls=load_json(controls_path);crops={}
    for row in crop_rows:
        episode=row['episode'];item=inputs[episode];original=by_source[item['source_video_id']]
        if (row['status']!='complete' or any(row[k]!=item[k] for k in ['source_video_id','vid','qid'])
                or row['cache_sha256']!=original['cache_sha256'] or row['original_prediction_sha256']!=original['prediction_sha256']):
            raise ValueError('Frozen TRAIN crop source/prediction/cache differs')
        selected_crop={k:row['selected'][k] for k in ['start','end','score']}
        if selected_crop!=controls['frozen_crop'][episode]:raise ValueError('Frozen crop selection differs from equal-information control')
        crops[episode]=selected_crop
    projection_result=PROJECTION.parent/'result.json';bind(provenance,projection_result)
    if load_json(projection_result)['projection_sha256']!=PROJECTION_SHA:raise ValueError('Original CLIP projection receipt differs')
    for path in [PROJECTION.parent/'config.json',PROJECTION.parent/'control.json']:bind(provenance,path)
    bind(provenance,PROJECTION,PROJECTION_SHA)
    output.mkdir(parents=True)
    return finish(output,inputs,labels,crops,sources,teacher['source_order'],rows,checkpoint,checkpoint_sha,
                  PROJECTION,PROJECTION_SHA,provenance,top['screening'],False,'production')


def fixture_inputs(output,representation,scenario='integration'):
    import numpy as np
    if scenario not in ['integration','certificate_failure']:raise ValueError('Known synthetic scenario required')
    output=fresh_output(output);representation=Path(representation).resolve();provenance={}
    teacher,inputs,labels,checkpoint,checkpoint_sha=teacher_metadata(representation,provenance,True)
    sources=['synthetic-'+str(i) for i in range(94)];forced=sources[:4]
    if teacher['source_order']!=forced:raise ValueError('Synthetic fixture must preserve original four source identities')
    cache_by_source={row['source_video_id']:row for row in teacher['cache_rows']}
    for source,row in cache_by_source.items():
        path=Path(row['cache_path']).resolve()
        if not path.is_relative_to(representation) or path.suffix!='.npz':raise ValueError('Only teacher fixture caches may be copied')
        bind(provenance,path,row['cache_sha256'])
    for i,source in enumerate(sources[4:],4):
        shown=[0.,2.] if i%2==0 else [8.,10.]
        candidates=[dict(start=shown[0],end=shown[1],score=.9-rank*.01,rank=rank+1) for rank in range(10)]
        for intent,target in enumerate([[0.,2.],[8.,10.]]):
            episode=source+':'+str(intent)
            inputs[episode]=dict(source_video_id=source,vid=source+'_0_12',qid=1,query='synthetic',duration=12.,
                                 shown=shown,candidates=candidates,response=relation(target,shown))
            labels[episode]=dict(source_video_id=source,split='train',target=target)
    validate_inputs(inputs,labels,source_count=94);validate_methods(inputs,sources)
    output.mkdir(parents=True);copies=output/'fixture-caches';copies.mkdir();rows=[]
    for i,source in enumerate(sources):
        parent_row=cache_by_source[source] if source in forced else cache_by_source[forced[0]]
        path=copies/f'cache-{i:02}.npz'
        with Path(parent_row['cache_path']).open('rb') as original,path.open('xb') as destination:shutil.copyfileobj(original,destination)
        item=next(v for v in inputs.values() if v['source_video_id']==source)
        rows.append({**{k:item[k] for k in ['source_video_id','vid','qid','query','duration']},'cache_path':str(path),
                     'cache_sha256':digest(path),'frames':parent_row['frames'],'tokens':parent_row['tokens']})
    projection=output/'text-projection.npy'
    with projection.open('xb') as stream:np.save(stream,np.eye(4,dtype=np.float32),allow_pickle=False)
    crops={i:dict(start=v['shown'][0],end=v['shown'][1],score=v['candidates'][0]['score']) for i,v in inputs.items()}
    screening=dict(original_pool=400,informative_train=94,synthetic=True,split_counts=dict(train=200,development=80,confirmation=120))
    return finish(output,inputs,labels,crops,sources,forced,rows,checkpoint,checkpoint_sha,projection,digest(projection),
                  provenance,screening,True,scenario)


def validate_preparation(output):
    output=Path(output).resolve()
    if not output.is_relative_to(ROOT/'outputs') or 'Confidential' in output.parts:raise ValueError('Implementation prepared output required')
    descriptor=load_json(output/'preparation.json')
    for path,expected in descriptor['input_sha256'].items():bind({},path,expected)
    for path,expected in descriptor['parent_provenance_sha256'].items():bind({},path,expected)
    folder=output/'inputs'
    values=[load_json(folder/name) for name in INPUT_NAMES]
    validate_values(*values[:5],descriptor['source_order'],descriptor['representation_sources'],values[5])
    if descriptor['split']!=values[5]:raise ValueError('Descriptor split differs from exact normalized split')
    if ([r['source_video_id'] for r in descriptor['cache_rows']]!=descriptor['source_order']
            or len({r['cache_path'] for r in descriptor['cache_rows']})!=94):
        raise ValueError('All94 distinct cache paths required')
    inputs=values[0]
    for row in descriptor['cache_rows']:
        item=next(v for v in inputs.values() if v['source_video_id']==row['source_video_id'])
        if any(row[k]!=item[k] for k in ['source_video_id','vid','qid','query','duration']):
            raise ValueError('Cached feature source/clip/query metadata differs')
        if descriptor['input_sha256'][row['cache_path']]!=row['cache_sha256']:
            raise ValueError('Cache descriptor/input hash differs')
    if (descriptor['input_sha256'][descriptor['representation_path']]!=descriptor['representation_sha256']
            or descriptor['input_sha256'][descriptor['projection_path']]!=descriptor['projection_sha256']):
        raise ValueError('Representation/projection descriptor bindings differ')
    return dict(status='verified',sources=94,episodes=188,fit_episodes=140,holdout_episodes=48,model_calls=0,quality_scores_computed=0)


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--output',required=True,type=Path)
    p=sub.add_parser('fixture');p.add_argument('--output',required=True,type=Path);p.add_argument('--representation',required=True,type=Path);p.add_argument('--scenario',choices=['integration','certificate_failure'],default='integration')
    p=sub.add_parser('validate');p.add_argument('--prepared',required=True,type=Path)
    args=parser.parse_args()
    if args.command=='prepare':value=prepare_inputs(args.output)
    elif args.command=='fixture':value=fixture_inputs(args.output,args.representation,args.scenario)
    else:value=validate_preparation(args.prepared)
    import json
    print(json.dumps(value,indent=2))


if __name__=='__main__':main()
