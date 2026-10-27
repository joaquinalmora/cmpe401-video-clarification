"""Process E2E for fit-only media provenance; fixtures contain no real evidence.

Failure modes: decoding closed rows, escaped-container boundary errors, changed
lineage/media, duplicate/malformed selected JSON, reordered identities, partial
cohorts, stale hashes, privileged metadata and escaped paths.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'src/clarify_video/studio_fit_media.py'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,indent=2)+'\n')


def fixture(root):
    parent=root/'parent';audit=root/'audit';freeze=root/'freeze.json';methods={};plan=[];rows=[];provenance={};fits=[]
    chosen=set(range(0,140,2))
    for index in range(197):
        source=f'fixture{index:03}';vid=source+'_0_12';identity=dict(source_video_id=source,vid=vid,qid=index)
        item=dict(identity,query='Synthetic {quoted} "query" \\ only',duration=12.,split='train' if index<145 else 'development',media_url='https://example.invalid/'+vid)
        plan.append(item)
        if index in chosen:
            fits.append(source);case=audit/'original'/f'case-{index:04}';case.mkdir(parents=True)
            candidates=[dict(start=4.,end=6.,score=.9-rank*.01,rank=rank) for rank in range(1,11)]
            for reply in ['earlier','later']:methods[source+'-'+reply]=dict(identity,query=item['query'],duration=12.,shown=[4.,6.],candidates=candidates,response=reply)
            prediction=case/'prediction.json';write(prediction,dict(identity,candidates=candidates));media=case/'video.mp4';media.write_bytes(('synthetic-video-'+source).encode())
            provenance[str(prediction)]=sha(prediction)
            rows.append(json.dumps(dict(identity,status='complete',prediction=json.loads(prediction.read_text()),prediction_path=str(prediction),prediction_sha256=sha(prediction),media_path=str(media),media_sha256=sha(media),media_bytes=media.stat().st_size)))
        else:
            # Semantically invalid JSON is deliberate: a decoder must never see
            # this opaque closed-row sentinel, including nested/escaped braces.
            rows.append('{"DO_NOT_DECODE_CLOSED_SENTINEL":INVALID,"nested":[{"s":"\\\" } ] \\\\ end"}]}')
    aggregate=audit/'original/result.json';aggregate.write_text('{"status":"complete","rows":[\n'+',\n'.join(rows)+'\n],"tail":"DO_NOT_READ_TAIL"}')
    provenance[str(aggregate)]=sha(aggregate)
    write(parent/'inputs/method-inputs.json',methods)
    write(freeze,dict(synthetic=True,rows=plan))
    write(audit/'manifest.json',dict(synthetic=True,freeze_path=str(freeze),freeze_sha256=sha(freeze)))
    write(parent/'manifest.json',dict(synthetic=True,fit_sources=fits,input_sha256={str(parent/'inputs/method-inputs.json'):sha(parent/'inputs/method-inputs.json')},parent_provenance_sha256=provenance))
    return dict(parent=parent,audit=audit,freeze=freeze,selected=sorted(chosen),rows=rows)


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[];case=fixture(output/'fixture')
    def command(name,valid=True,**overrides):
        paths={key:case[key] for key in ['parent','audit','freeze']}|overrides
        args=[sys.executable,'-B',str(CLI),'--output',str(output/name)]
        for key,path in paths.items():
            args+=['--fixture-'+key,str(path),'--fixture-'+key+'-sha',sha(path/'manifest.json' if key in ['parent','audit'] else path)]
        r=subprocess.run(args,capture_output=True,text=True,timeout=30,env=os.environ|dict(PYTHONDONTWRITEBYTECODE='1'))
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        assert 'DO_NOT_DECODE_CLOSED_SENTINEL' not in r.stdout+r.stderr
        return json.loads((output/name/'manifest.json').read_text()) if valid else r
    result=command('valid')
    assert result['status']=='complete' and len(result['rows'])==70 and result['selected_indices']==case['selected']
    assert [row['source_video_id'] for row in result['rows']]==[f'fixture{i:03}' for i in case['selected']]
    assert result['decoded_row_indices']==case['selected'] and result['annotation_targets_read'] is False and result['quality_scoring'] is False
    assert (output/'valid/selected-index-lock.json').exists()
    checks.append('full70-source/140-intent metadata normalizes in fit order without decoding opaque closed sentinels')
    instrument=r"""
import io,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'src'))
from clarify_video.studio_fit_media import selected_rows,strict
payload=Path(sys.argv[2]).read_bytes();selected=json.loads(sys.argv[3]);seen=[]
# Independently locate the known final fixture record (without parsing skipped
# objects), then make any parser read beyond that exact byte fail.
last=b'"source_video_id": "fixture138"'
start=payload.index(last)
# Fixture records are one physical line; final selected record ends at newline.
boundary=payload.index(b'\n',start)
class Guard(io.BytesIO):
 def read(self,n=-1):
  assert n==1,'Only bounded single-byte reads are allowed'
  assert self.tell()<boundary,'Read past final selected object'
  return super().read(n)
def decode(index,raw):
 assert index in selected,'Nonselected decoder call'
 assert b'DO_NOT_DECODE_CLOSED_SENTINEL' not in raw
 seen.append(index);return strict(raw)
rows=list(selected_rows(Guard(payload),selected,decode))
assert seen==selected and len(rows)==70
print(json.dumps({'status':'passed','decoded_indices':seen,'read_boundary':boundary}))
"""
    r=subprocess.run([sys.executable,'-B','-c',instrument,str(ROOT),str(case['audit']/'original/result.json'),json.dumps(case['selected'])],capture_output=True,text=True,timeout=15)
    (output/'decoder-boundary.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    checks.append('instrumented decoder receives exactly70 selected objects and scanner stops at final selected brace across escaped/nested containers')
    audit=r"""
import json,runpy,sys
from pathlib import Path
aggregate=Path(sys.argv[1]);output=Path(sys.argv[2]);cli=sys.argv[3];args=sys.argv[4:];reads=0
def hook(event,values):
 global reads
 if event=='open' and str(values[0])==str(aggregate) and values[1]=='r':
  assert (output/'selected-index-lock.json').exists(),'Aggregate opened before selection lock'
  reads+=1
sys.addaudithook(hook);sys.argv=[cli,*args];runpy.run_path(cli,run_name='__main__')
assert reads>=3
"""
    args=['--output',str(output/'lock-order')]
    for key in ['parent','audit','freeze']:
        path=case[key];args+=['--fixture-'+key,str(path),'--fixture-'+key+'-sha',sha(path/'manifest.json' if key in ['parent','audit'] else path)]
    r=subprocess.run([sys.executable,'-B','-c',audit,str(case['audit']/'original/result.json'),str(output/'lock-order'),str(CLI),*args],capture_output=True,text=True,timeout=20)
    (output/'lock-order.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    checks.append('actual CLI opens aggregate bytes only after persisting selected-index lock and hashes it again before finalization')
    media=case['audit']/'original/case-0000/video.mp4';original=media.read_bytes();media.write_bytes(original+b'changed')
    command('media-changed',valid=False);assert (output/'media-changed/selected-index-lock.json').exists() and not (output/'media-changed/manifest.json').exists();media.write_bytes(original)
    media.rename(media.with_suffix('.saved'));command('media-missing',valid=False);media.with_suffix('.saved').rename(media)
    checks.append('changed or missing selected media fails wholecohort with retained lock and no completed manifest')
    aggregate=case['audit']/'original/result.json';original=aggregate.read_bytes();parent_manifest=case['parent']/'manifest.json';parent_original=parent_manifest.read_bytes()
    def replace_aggregate(raw):
        aggregate.write_bytes(raw);m=json.loads(parent_original);m['parent_provenance_sha256'][str(aggregate)]=sha(aggregate);write(parent_manifest,m)
    first=case['rows'][0]
    duplicate=first[:-1]+',"source_video_id":"fixture000"}'
    replace_aggregate(original.replace(first.encode(),duplicate.encode(),1));command('duplicate-selected',valid=False)
    replace_aggregate(original.replace(first.encode(),first.replace('fixture000','fixture002').encode(),1));command('reordered-selected',valid=False)
    replace_aggregate(original[:original.index(b'fixture138')]);command('truncated-selected',valid=False)
    aggregate.write_bytes(original);parent_manifest.write_bytes(parent_original)
    for name in ['duplicate-selected','reordered-selected','truncated-selected']:assert not (output/name/'manifest.json').exists()
    checks.append('duplicate selected keys, reordered identity and truncation refuse without exposing skipped rows')
    freeze=case['freeze'];freeze_original=freeze.read_bytes();f=json.loads(freeze_original);f['rows'][0]['target']=[1,2];write(freeze,f)
    # Make audit freeze binding current so privileged schema, not stale SHA, is exercised.
    audit_manifest=case['audit']/'manifest.json';audit_original=audit_manifest.read_bytes();a=json.loads(audit_original);a['freeze_sha256']=sha(freeze);write(audit_manifest,a)
    command('privileged-plan',valid=False);freeze.write_bytes(freeze_original);audit_manifest.write_bytes(audit_original)
    f=json.loads(freeze_original);f['rows'][0]['split']='development';f['rows'][145]['split']='train';write(freeze,f);a=json.loads(audit_original);a['freeze_sha256']=sha(freeze);write(audit_manifest,a)
    command('wrong-split',valid=False);freeze.write_bytes(freeze_original);audit_manifest.write_bytes(audit_original)
    aggregate.write_bytes(original+b' ');command('wrong-aggregate-hash',valid=False);aggregate.write_bytes(original)
    checks.append('privileged plan fields, nonTRAIN membership and stale aggregate hash refuse without a reduced cohort')
    forbidden=output/'Confidential'/'unopened';r=subprocess.run([sys.executable,'-B',str(CLI),'--output',str(forbidden)],capture_output=True,text=True,timeout=10)
    (output/'confidential-refusal.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and 'Confidential lexical path forbidden' in r.stderr and not forbidden.parent.exists()
    copied=output/'escaped-parent';copied.symlink_to('/tmp/studio-normalizer-foreign-unopened',target_is_directory=True)
    r=subprocess.run([sys.executable,'-B',str(CLI),'--output',str(output/'symlink-refusal'),'--fixture-parent',str(copied),'--fixture-parent-sha','0'*64,'--fixture-audit',str(case['audit']),'--fixture-audit-sha',sha(case['audit']/'manifest.json'),'--fixture-freeze',str(freeze),'--fixture-freeze-sha',sha(freeze)],capture_output=True,text=True,timeout=10)
    (output/'symlink-refusal.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and 'Implementation outputs only' in r.stderr and not (output/'symlink-refusal').exists()
    # The public lower-level API must not relabel arbitrary supplied fixtures as
    # production. Production always uses the three fixed paths and hashes.
    unsafe=r"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'src'))
from clarify_video.studio_fit_media import normalize_from
from clarify_video.studio_natural_selection import digest
root=Path(sys.argv[2]);normalize_from(Path(sys.argv[3]),root/'parent',digest(root/'parent/manifest.json'),root/'audit',digest(root/'audit/manifest.json'),root/'freeze.json',digest(root/'freeze.json'),synthetic=False)
"""
    r=subprocess.run([sys.executable,'-B','-c',unsafe,str(ROOT),str(output/'fixture'),str(output/'not-production')],capture_output=True,text=True,timeout=20)
    (output/'production-override.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and not (output/'not-production').exists(),r.stdout+r.stderr
    checks.append('Confidential paths and unlabelled fixture-to-production overrides refuse before output or evidence access')
    mutate=r"""
import runpy,sys
from pathlib import Path
aggregate=Path(sys.argv[1]);cli=sys.argv[2];reads=0
def hook(event,values):
 global reads
 if event=='open' and str(values[0])==str(aggregate) and values[1]=='r':
  reads+=1
  if reads==2:
   with aggregate.open('ab') as changed:changed.write(b' changed-after-initial-hash')
sys.addaudithook(hook);sys.argv=[cli,*sys.argv[3:]];runpy.run_path(cli,run_name='__main__')
"""
    args=['--output',str(output/'aggregate-mutated')]
    for key in ['parent','audit','freeze']:
        path=case[key];args+=['--fixture-'+key,str(path),'--fixture-'+key+'-sha',sha(path/'manifest.json' if key in ['parent','audit'] else path)]
    r=subprocess.run([sys.executable,'-B','-c',mutate,str(aggregate),str(CLI),*args],capture_output=True,text=True,timeout=20)
    (output/'aggregate-mutated.log').write_text(r.stdout+r.stderr)
    assert r.returncode!=0 and 'Aggregate or selection changed during normalization' in r.stderr and not (output/'aggregate-mutated/manifest.json').exists()
    aggregate.write_bytes(original)
    checks.append('real aggregate byte mutation after initial hash is refused by final rehash without a completed manifest')
    malformed=r"""
import io,sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'src'))
from clarify_video.studio_fit_media import selected_rows
cases=[b' '*4097+b'{"status":"complete","rows":[{}]}',b'{"status":"complete","rows":[{"s":"'+b'x'*131072+b'"},{}]}',b'{"status":"complete","rows":[{"nested":[}],{}]}']
for raw in cases:
 try:list(selected_rows(io.BytesIO(raw),[1]))
 except ValueError as error:
  assert 'xxx' not in str(error)
 else:raise AssertionError('Malformed structural boundary accepted')
print('bounded structural refusals passed')
"""
    r=subprocess.run([sys.executable,'-B','-c',malformed,str(ROOT)],capture_output=True,text=True,timeout=15)
    (output/'structural-limits.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
    checks.append('header/object limits and malformed nested-container structure refuse with positional diagnostics only')
    receipt=dict(status='passed',checks=checks,check_count=len(checks),synthetic_only=True,real_model_calls=0)
    write(output/'receipt.json',receipt);return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path)
    print(json.dumps(run(p.parse_args().output.resolve()),indent=2))
