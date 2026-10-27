"""Export only sealed target-free decisions from a closed fixed70/140 batch."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]
MODULES=['studio_session.py','studio_routing.py','feedback_protocol.py','metrics.py']
FIELDS=['source_video_id','vid','qid','query','duration']


def permitted(path):
    path=Path(path)
    if 'Confidential' in path.parts:raise ValueError('Confidential paths forbidden')
    path=path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation outputs required')
    return path


def digest(path):return hashlib.sha256(permitted(path).read_bytes()).hexdigest()
def read(path):return json.loads(permitted(path).read_text())


def export(prepared,output):
    prepared=permitted(prepared);output=permitted(output)
    if output.exists():raise FileExistsError('Fresh export required')
    ending=read(prepared/'ending.json')
    if ending['status']!='complete' or not ending['quality_scored'] or ending['source_count']!=70 or ending['episode_count']!=140:raise ValueError('Only complete fixed70/140 ending can export')
    state=read(prepared/'ledger/state.json')
    if state['active_stage'] is not None or state['status']!='idle' or digest(prepared/'ledger/state.json')!=ending['ledger_sha256'] or digest(prepared/'ledger/plan.json')!=state['plan_sha256'] or ending['charged_seconds']>7200 or state['heavy_process_wall_seconds_used']!=ending['charged_seconds'] or abs(sum(r['wall_seconds'] for r in state['stage_receipts'])-ending['charged_seconds'])>1e-6:raise ValueError('Closed recorded ledger required')
    m=read(prepared/'manifest.json')
    if m['scope']!='studio-routing-benchmark-v1' or digest(prepared/'manifest.json')!=read(prepared/'manifest-freeze.json')['manifest_sha256']:raise ValueError('Frozen batch manifest required')
    record_path=prepared/'scoring/records.json'
    if digest(record_path)!=ending['records_sha256']:raise ValueError('Recorded decisions seal differs')
    identities_path=prepared/'inputs/identities.json';index_path=prepared/'inputs/source-index.json'
    for path in [identities_path,index_path]:
        if digest(path)!=m['input_sha256'][str(path)]:raise ValueError('Target-free identity seal differs')
    records=read(record_path);identities=read(identities_path);rows=read(index_path)
    if len(rows)!=70 or [r['source_video_id'] for r in rows]!=m['source_order']:raise ValueError('Exact source order required')
    sources={row['source_video_id']:{key:row[key] for key in FIELDS+['media_sha256']} for row in rows}
    data=dict(records=records,identities=identities,sources=sources,source_order=m['source_order'],checkpoint_sha256=m['checkpoint_sha256'])
    archive=read(prepared/'frozen-source-index.json');code={};source_sha={}
    for name in MODULES:
        matches=[row for row in archive['files'] if row['original_path'].endswith('/src/clarify_video/'+name)]
        if len(matches)!=1:raise ValueError('Unique frozen engine source required')
        row=matches[0];path=permitted(prepared/row['archive_path'])
        if not path.is_relative_to(prepared/'frozen-source') or digest(path)!=row['sha256'] or row['sha256']!=m['source_sha256'][row['original_path']]:raise ValueError('Frozen engine source seal differs')
        code[name]=path.read_bytes();source_sha[name]=row['sha256']
    output.mkdir(parents=True,exist_ok=False);bundle=output/'bundle';package=bundle/'replay_engine';package.mkdir(parents=True)
    for name,content in code.items():(package/name).write_bytes(content)
    (package/'__init__.py').write_text('"""Hash-bound pure decision replay engine."""\n')
    driver=ROOT/'scripts/studio_routing_replay_driver.py';shutil.copyfile(driver,bundle/'replay.py')
    (bundle/'records.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    cohort='a generated synthetic fixture' if m['mode']=='synthetic' else 'reused TRAIN'
    (bundle/'README.txt').write_text('Run: python -I -B replay.py --output fresh-receipt.json\nLocal recorded-decision replay; categorical replies were SIMULATED on '+cohort+'.\nNo annotations, targets, quality numbers, media, models or operation ledgers included.\nNo accuracy, human-benefit, or numerical encoder reproduction claim.\nHash seals establish byte consistency, not third-party authenticity or a new closed-process audit.\n')
    files={p.relative_to(bundle).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(bundle.rglob('*')) if p.is_file()}
    manifest=dict(scope='studio-routing-portable-replay-v1',files=files,engine_source_sha256=source_sha,
        input_sha256={name:digest(prepared/name) for name in ['manifest.json','ending.json','scoring/records.json','inputs/identities.json','inputs/source-index.json','ledger/state.json']},
        exporter_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),simulated_replies=True,synthetic_fixture=m['mode']=='synthetic',reused_train=m['mode']=='live',annotation_targets_included=False,quality_numbers_included=False,encoder_reproduction=False)
    (bundle/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    # Verify through the exact copied driver before releasing the local zip.
    spec=importlib.util.spec_from_file_location('_portable_studio_replay',bundle/'replay.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    receipt=module.verify(bundle)
    with zipfile.ZipFile(output/'replay.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(bundle.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                info=zipfile.ZipInfo(path.relative_to(bundle).as_posix(),date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,path.read_bytes())
    receipt.update(zip_sha256=digest(output/'replay.zip'),manifest_sha256=digest(bundle/'manifest.json'))
    (output/'export-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();print(json.dumps(export(args.prepared,args.output)))
