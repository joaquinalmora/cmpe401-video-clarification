"""Portable stdlib replay: validates recorded decisions, not encoder or quality."""
import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys


def read(path):
    return json.loads(path.read_text())


def verify(bundle):
    bundle=Path(bundle).resolve();manifest=read(bundle/'manifest.json')
    if manifest['scope']!='studio-routing-portable-replay-v1':raise ValueError('Unknown bundle scope')
    for name,expected in manifest['files'].items():
        path=(bundle/name).resolve()
        if not path.is_relative_to(bundle) or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:raise ValueError('Bundle file seal differs: '+name)
    sys.path.insert(0,str(bundle))
    routing=importlib.import_module('replay_engine.studio_routing');engine=importlib.import_module('replay_engine.studio_session')
    modules=[routing,engine,importlib.import_module('replay_engine.feedback_protocol'),importlib.import_module('replay_engine.metrics')]
    if any(not Path(m.__file__).resolve().is_relative_to(bundle/'replay_engine') for m in modules):raise ValueError('Engine import escaped copied bundle')
    data=read(bundle/'records.json')
    if set(data)!={'records','identities','sources','source_order','checkpoint_sha256'}:raise ValueError('Exact target-free payload required')
    records=data['records'];identities=data['identities'];sources=data['sources'];order=data['source_order']
    if len(order)!=70 or len(set(order))!=70 or set(sources)!=set(order) or len(records)!=140 or set(records)!=set(identities):raise ValueError('Exact70sources/140episodes required')
    counts={source:0 for source in order};source_initials={};trace_count=0
    for episode,record in records.items():
        identity=identities[episode];routing._identity(identity);source=identity['source_video_id']
        if source not in counts:raise ValueError('Unknown source membership')
        row=sources[source]
        if set(row)!=routing.IDENTITY_FIELDS|{'media_sha256'} or {key:row[key] for key in routing.IDENTITY_FIELDS}!=identity:raise ValueError('Source identity differs')
        if set(record)!={'disposition','result'} or record['disposition']!='completed':raise ValueError('Only completed target-free records allowed')
        initial,crop=routing._result(record['result'])
        if initial['query']!=identity['query'] or initial['duration']!=identity['duration'] or initial['video_sha256']!=row['media_sha256'] or initial['checkpoint_sha256']!=data['checkpoint_sha256']:raise ValueError('Prediction query/media/checkpoint identity differs')
        encoded=json.dumps(initial,sort_keys=True,separators=(',',':'),allow_nan=False)
        if source in source_initials and source_initials[source]!=encoded:raise ValueError('Both source intents must share the same initial prediction')
        source_initials[source]=encoded
        counts[source]+=1
        for trace in record['result']['policies'].values():
            engine.replay(trace);trace_count+=1
    if any(value!=2 for value in counts.values()) or trace_count!=560:raise ValueError('Both fixed intents and all560controls required')
    return dict(status='replayed',scope=manifest['scope'],sources=70,episodes=140,trace_count=trace_count,copied_engine_imports_verified=True,
        third_party_dependencies_available={name:importlib.util.find_spec(name) is not None for name in ['numpy','scipy','torch','tensorflow']},inference_calls=0,
        simulated_replies=manifest['simulated_replies'],synthetic_fixture=manifest['synthetic_fixture'],reused_train=manifest['reused_train'],quality_scored=False,claim='Recorded target-free decision replay only; no encoder, accuracy or human-benefit reproduction.')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    if 'Confidential' in args.output.parts or 'Confidential' in args.output.resolve().parts:raise ValueError('Confidential output forbidden')
    if args.output.exists():raise FileExistsError('Fresh replay receipt required')
    result=verify(Path(__file__).resolve().parent)
    with args.output.open('x') as stream:stream.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
