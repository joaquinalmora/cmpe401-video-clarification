"""Cached-only portable560trace process proof; never runs prediction workers."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1];CLI=ROOT/'scripts/export_studio_routing_replay.py';DRIVER=ROOT/'scripts/studio_routing_replay_driver.py'
FIXTURE=ROOT/'outputs/studio-routing-canonical-final-QA-20261027/full'
EMPTY=ROOT/'outputs/intent-optional-reproduction-20261026/.venv/bin/python'

def run(output):
    output=output.resolve();output.mkdir(parents=True,exist_ok=False);checks=[]
    def command(name,prepared,valid=True):
        r=subprocess.run([sys.executable,'-B',str(CLI),'--prepared',str(prepared),'--output',str(output/name)],capture_output=True,text=True,timeout=30)
        (output/(name+'.log')).write_text(r.stdout+r.stderr);assert (r.returncode==0)==valid,r.stdout+r.stderr
    command('export',FIXTURE)
    with zipfile.ZipFile(output/'export/replay.zip') as z:
        assert len(z.namelist())==9,z.namelist()
        assert 'records.json' in z.namelist() and 'records.json.gz' not in z.namelist(),z.namelist()
        z.extractall(output/'isolated')
    portable=output/'isolated'
    bm=json.loads((portable/'manifest.json').read_text())
    assert bm['synthetic_fixture'] is True and bm['reused_train'] is False and bm['simulated_replies'] is True
    assert 'generated synthetic fixture' in (portable/'README.txt').read_text()
    r=subprocess.run([str(EMPTY),'-I','-B',str(portable/'replay.py'),'--output',str(output/'portable-receipt.json')],cwd=portable,capture_output=True,text=True,timeout=30)
    (output/'portable.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stdout+r.stderr
    receipt=json.loads((output/'portable-receipt.json').read_text());assert receipt['trace_count']==560 and receipt['episodes']==140 and receipt['sources']==70
    assert receipt['third_party_dependencies_available']==dict(numpy=False,scipy=False,torch=False,tensorflow=False)
    assert receipt['copied_engine_imports_verified'] and receipt['inference_calls']==0
    assert receipt['synthetic_fixture'] is True and receipt['reused_train'] is False
    checks.append('all560recorded policy traces replay in genuine empty stdlib environment from isolated extracted bundle')
    # Portable metadata corruption must fail even when its payload-byte seal is refreshed.
    data=json.loads((portable/'records.json').read_text());episode=next(iter(data['records']));data['identities'][episode]['query']='Wrong identity'
    (portable/'records.json').write_text(json.dumps(data))
    m=json.loads((portable/'manifest.json').read_text());m['files']['records.json']=hashlib.sha256((portable/'records.json').read_bytes()).hexdigest();(portable/'manifest.json').write_text(json.dumps(m))
    r=subprocess.run([str(EMPTY),'-I','-B',str(portable/'replay.py'),'--output',str(output/'wrong-identity.json')],capture_output=True,text=True,timeout=30)
    (output/'wrong-identity.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and not (output/'wrong-identity.json').exists()
    checks.append('wrong identity rejected independently of payload-byte seal')
    # A legally rehashed policy history still cannot change the shared initial
    # prediction for just one of the two fixed intents of the same source.
    with zipfile.ZipFile(output/'export/replay.zip') as z:z.extractall(output/'paired-fault')
    pair=output/'paired-fault';sys.path.insert(0,str(pair))
    from replay_engine import studio_routing as routing
    data=json.loads((pair/'records.json').read_text());episode=next(iter(data['records']))
    initial,crop=routing._result(data['records'][episode]['result']);initial=json.loads(json.dumps(initial));initial['candidates'][0]['score']=.81
    data['records'][episode]['result']=routing.complete_episode(routing.plan_episode(initial,data['records'][episode]['result']['reply']),crop)
    (pair/'records.json').write_text(json.dumps(data))
    m=json.loads((pair/'manifest.json').read_text());m['files']['records.json']=hashlib.sha256((pair/'records.json').read_bytes()).hexdigest();(pair/'manifest.json').write_text(json.dumps(m))
    r=subprocess.run([str(EMPTY),'-I','-B',str(pair/'replay.py'),'--output',str(output/'wrong-shared-initial.json')],capture_output=True,text=True,timeout=30)
    (output/'wrong-shared-initial.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and not (output/'wrong-shared-initial.json').exists()
    checks.append('legal per-intent trace rewrites cannot change the once-per-source shared initial prediction')
    # Copy only allowed export artifacts; never copy annotation files or media.
    case=output/'tampered';case.mkdir();
    for name in ['manifest.json','manifest-freeze.json','ending.json','frozen-source-index.json','ledger/state.json','ledger/plan.json','scoring/records.json','inputs/identities.json','inputs/source-index.json']:
        dest=case/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(FIXTURE/name,dest)
    index=json.loads((case/'frozen-source-index.json').read_text())
    for row in index['files']:
        if Path(row['original_path']).name in ['studio_session.py','studio_routing.py','feedback_protocol.py','metrics.py']:
            dest=case/row['archive_path'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(FIXTURE/row['archive_path'],dest)
    (case/'scoring/records.json').write_text('{}')
    command('records-tamper',case,False)
    ending=json.loads((case/'ending.json').read_text());ending['status']='incomplete';ending['quality_scored']=False;(case/'ending.json').write_text(json.dumps(ending))
    command('incomplete',case,False)
    command('overwrite',FIXTURE);r=subprocess.run([sys.executable,'-B',str(CLI),'--prepared',str(FIXTURE),'--output',str(output/'overwrite')],capture_output=True,text=True);assert r.returncode!=0
    command('confidential',ROOT/'outputs/Confidential/nope',False)
    checks.append('changed records/incomplete family/overwrite/Confidential refuse without export')
    receipt=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,inference_calls=0,source_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [CLI,DRIVER,Path(__file__).resolve()]})
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);run(p.parse_args().output)
