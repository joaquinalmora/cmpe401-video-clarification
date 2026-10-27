"""Export a verified generated-video history as one offline replay workbench."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import run_long_video as runner


def replay_bundle(prepared, output, evidence_mode):
    bundle=output/'replay';bundle.mkdir()
    engine=bundle/'replay_engine';engine.mkdir()
    for name in ['__init__.py','long_video.py','long_video_index.py','feedback_protocol.py','metrics.py']:
        shutil.copyfile(prepared/'source-archive/src/clarify_video'/name,engine/name)
    for source,name in [(prepared/'stages/coarse/features.json','features.json'),
                        (prepared/'index.json','index.json'),(prepared/'final-trace.json','trace.json'),
                        (ROOT/'scripts/long_video_replay_driver.py','replay.py')]:
        shutil.copyfile(source,bundle/name)
    (bundle/'README.txt').write_text(
        'From any directory: python3 -I -B /path/to/replay/replay.py --output /fresh/receipt.json\n'
        'Standard library only. Recomputes recorded global feature cosines/window means and five decision events.\n'
        'Uses recorded scores for deterministic decision replay; numerical comparison tolerance 1e-12.\n'
        'Generated-video evidence only; does not rerun encoders, score quality, prove authorship or measure new latency.\n')
    runner.write(bundle/'manifest.json',dict(scope='generated-video-feature-replay-v1',evidence_mode=evidence_mode,
        original_manifest_sha256=runner.sha(prepared/'manifest.json'),generated_source=True,annotation_targets=False,
        files={str(p.relative_to(bundle)):runner.sha(p) for p in sorted(bundle.rglob('*')) if p.is_file()}))
    return runner.sha(bundle/'manifest.json')


def export(prepared,output):
    prepared=runner.permitted(prepared);output=runner.permitted(output)
    if output.exists():raise ValueError('Fresh viewer output required')
    if not (prepared/'ending.json').exists() or runner.read(prepared/'ending.json')['status']!='complete':
        raise ValueError('A completed closed run is required; partial histories cannot become a viewer')
    verified=runner.verify(prepared)
    if verified['run_outcome']!='complete':raise ValueError('Completed operational verification required')
    manifest=runner.manifest_at(prepared);ending=runner.read(prepared/'ending.json')
    raw_trace=(prepared/'final-trace.json').read_bytes();trace=json.loads(raw_trace)
    raw_video=Path(manifest['video_path']).read_bytes()
    if hashlib.sha256(raw_video).hexdigest()!=manifest['video_sha256']:raise ValueError('Original video bytes changed')
    index=runner.read(prepared/'index.json');state=trace['state']
    order={request['window_id']:i for i,request in enumerate(state['requests'])}
    controls={p.parent.name:runner.read(p) for p in (prepared/'stages').glob('*/control.json')}
    windows=[]
    for entry,region in zip(index['index']['entries'],state['windows'],strict=True):
        identifier=entry['window_id'];priority=order.get(identifier)
        windows.append(dict(windowId=identifier,region=region,relevance=entry['relevance'],selected=priority is not None,
            priority=priority,status='complete' if priority is not None else 'not_requested',
            workerSeconds=controls[f'retrieval-{priority}']['wall_seconds'] if priority is not None else None))
    work=ending['model_work']
    payload=dict(schemaVersion=1,evidenceMode='real_models_generated_video' if manifest['mode']=='live' else 'synthetic_fixture',
        sourceTitle='Generated 300-second video',query=manifest['query'],duration=300,reply=state['reply'],
        shown=state['shown'],selected=state['selected'],candidates=state['candidates'],coverage=state['coverage'],windows=windows,
        metrics=dict(executionSeconds=ending['execution_seconds'],grossChargedSeconds=ending['charged_seconds'],grossCapSeconds=900,
            peakRssBytes=max(c['peak_tree_rss_bytes'] for c in controls.values()),coarseFrames=150,
            coarseImageForwards=work['coarse_encoder']['image_batches_confirmed'],coarseTextForwards=work['coarse_encoder']['text_confirmed'],
            localizerCalls=work['localizer_calls_confirmed'],videoEncodingRequests=work['window_video_encoding_requests_confirmed'],
            textEncodingRequests=work['window_text_encoding_requests_confirmed'],cpuThreads=2),
        traceBase64=base64.b64encode(raw_trace).decode(),videoBase64=base64.b64encode(raw_video).decode())
    asset_paths=[ROOT/'web/long-video'/name for name in ['index.html','style.css','app.mjs']]
    assets={p.name:p.read_text() for p in asset_paths}
    template=assets['index.html']
    for marker in ['__VIEW_CSS__','__VIEW_JS__','__RUN_DATA__']:
        if template.count(marker)!=1:raise ValueError('Exactly one viewer template marker required: '+marker)
    data=json.dumps(payload,ensure_ascii=True,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    page=template.replace('__VIEW_CSS__',assets['style.css']).replace('__VIEW_JS__',assets['app.mjs']).replace('__RUN_DATA__',data)
    output.mkdir(parents=True)
    with (output/'index.html').open('x') as stream:stream.write(page)
    replay_manifest_sha256=replay_bundle(prepared,output,payload['evidenceMode'])
    runner.write(output/'verification.json',verified)
    receipt=dict(status='exported',scope='Offline recorded generated-video view; no new inference or quality scoring',
        evidence_mode=payload['evidenceMode'],prepared=str(prepared),manifest_sha256=runner.sha(prepared/'manifest.json'),
        final_trace_sha256=hashlib.sha256(raw_trace).hexdigest(),video_sha256=hashlib.sha256(raw_video).hexdigest(),
        html_sha256=runner.sha(output/'index.html'),replay_manifest_sha256=replay_manifest_sha256,new_model_calls=0,
        source_sha256={str(p.relative_to(ROOT)):runner.sha(p) for p in [Path(__file__).resolve(),ROOT/'scripts/long_video_replay_driver.py',*asset_paths]})
    runner.write(output/'receipt.json',receipt)
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();result=export(args.prepared,args.output)
    print(json.dumps(dict(status=result['status'],output=str(args.output),new_model_calls=0),indent=2))
