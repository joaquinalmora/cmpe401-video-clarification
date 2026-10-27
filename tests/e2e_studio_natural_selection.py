"""Synthetic process proof: fixed first-source provenance, never annotations.

Failures considered: wrong first member, changed lineage, lost/mismatched media,
privileged method fields, accidental parsing beyond aggregate's first row and
silent redrawing. No actual parent, media, model or cohort files are read.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'src/clarify_video/studio_natural_selection.py'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def run(output):
    output.mkdir(parents=True,exist_ok=False);checks=[]
    def fixture(name,change=None):
        base=output/name;parent=base/'parent';audit=base/'audit';case=audit/'original/case-0000';case.mkdir(parents=True);(parent/'inputs').mkdir(parents=True)
        media=case/'video.mp4';media.write_bytes(b'synthetic media bytes; no decoding or real video')
        prediction=case/'prediction.json';prediction.write_text(json.dumps(dict(source_video_id='synthetic-000',vid='synthetic-000_0_12',qid=3,candidates=[])))
        row=dict(source_video_id='synthetic-000',vid='synthetic-000_0_12',qid=3,status='complete',media_path=str(media),media_sha256=sha(media),media_bytes=media.stat().st_size,prediction_path=str(prediction),prediction_sha256=sha(prediction))
        if change=='wrong-first':row['source_video_id']='synthetic-001'
        aggregate=audit/'original/result.json'
        aggregate.write_bytes(b'{"status":"complete","rows":['+json.dumps(row).encode()+b',THIS SECOND RECORD IS INTENTIONALLY NOT JSON')
        methods={}
        for number in range(70):
            for reply in ['earlier','later']:
                methods[f'episode-{number}-{reply}']=dict(source_video_id=f'synthetic-{number:03}',vid=f'synthetic-{number:03}_0_12',qid=3+number,query='synthetic fixed query',duration=12.,shown=[4.,6.],candidates=[dict(start=4.,end=6.,score=.8-i*.01,rank=i+1) for i in range(10)],response=reply)
        if change=='privileged':methods['episode-0-earlier']['target']=[0,2]
        method_path=parent/'inputs/method-inputs.json';method_path.write_text(json.dumps(methods))
        m=dict(synthetic=True,fit_sources=[f'synthetic-{i:03}' for i in range(70)],input_sha256={str(method_path):sha(method_path)},parent_provenance_sha256={str(prediction):sha(prediction),str(aggregate):sha(aggregate)})
        (parent/'manifest.json').write_text(json.dumps(m));return parent,audit,sha(parent/'manifest.json'),media
    def call(name,fixture_data,valid=True):
        parent,audit,manifest_sha,_=fixture_data;destination=output/(name+'.json')
        r=subprocess.run([sys.executable,'-B',str(MODULE),'--fixture-parent',str(parent),'--fixture-sha',manifest_sha,'--fixture-audit',str(audit),'--output',str(destination)],capture_output=True,text=True,timeout=10)
        (output/(name+'.log')).write_text(r.stdout+r.stderr)
        assert (r.returncode==0)==valid,r.stdout+r.stderr
        if not valid:assert not destination.exists();return r
        return json.loads(destination.read_text())
    data=fixture('valid');selected=call('selected',data)
    assert selected['selection']==dict(source_video_id='synthetic-000',vid='synthetic-000_0_12',qid=3,query='synthetic fixed query',duration=12.)
    assert selected['media_path']==str(data[3]) and selected['media_sha256']==sha(data[3])
    assert not selected['annotation_targets_read'] and not selected['quality_scoring'] and selected['no_redraw']
    assert selected['scripted_reply']=='later' and set(selected)=={'scope','selection','media_path','media_sha256','media_bytes','provenance_sha256','scripted_reply','annotation_targets_read','quality_scoring','no_redraw'}
    checks.append('fixed first fitting source selected from hash-bound case0; malformed second aggregate row is never parsed')
    wrong=fixture('wrong-member','wrong-first')
    alternative=wrong[1]/'original/case-0001';alternative.mkdir();(alternative/'video.mp4').write_bytes(b'unused alternate candidate')
    call('wrong-member-refused',wrong,valid=False)
    call('privileged-method-refused',fixture('privileged','privileged'),valid=False)
    missing=fixture('missing-media');missing[3].unlink();call('missing-media-refused',missing,valid=False)
    changed=fixture('changed-media');changed[3].write_bytes(b'changed media bytes');call('changed-media-refused',changed,valid=False)
    provenance=fixture('changed-provenance');(provenance[1]/'original/case-0000/prediction.json').write_text('{}');call('changed-provenance-refused',provenance,valid=False)
    parent_hash=fixture('parent-hash');call('parent-hash-refused',(parent_hash[0],parent_hash[1],'0'*64,parent_hash[3]),valid=False)
    checks.append('wrong first membership never redraws; privileged fields, missing/changed media and lineage hashes refuse')
    copied=fixture('non-synthetic');manifest=copied[0]/'manifest.json';m=json.loads(manifest.read_text());m['synthetic']=False;manifest.write_text(json.dumps(m))
    call('non-synthetic-override',(copied[0],copied[1],sha(manifest),copied[3]),valid=False)
    forbidden=subprocess.run([sys.executable,'-B',str(MODULE),'--fixture-parent',str(output/'Confidential'/'unopened'),'--fixture-sha','0'*64,'--fixture-audit',str(data[1]),'--output',str(output/'forbidden.json')],capture_output=True,text=True)
    (output/'forbidden.log').write_text(forbidden.stdout+forbidden.stderr)
    assert forbidden.returncode and 'Confidential lexical path forbidden' in forbidden.stderr and not (output/'Confidential').exists()
    checks.append('fixture overrides require synthetic authority; Confidential path refused before traversal')
    linked=fixture('foreign-manifest-link');manifest_link=linked[0]/'manifest.json';manifest_link.unlink();manifest_link.symlink_to('/tmp/never-opened-natural-manifest.json')
    symlink_refusal=call('foreign-manifest-link-refused',linked,valid=False)
    assert 'Implementation outputs only' in symlink_refusal.stderr
    checks.append('fixture manifest symlinks are scope-checked before reading')
    probe=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--probe-stream','--output',str(output/'stream-proof.json')],capture_output=True,text=True,timeout=10)
    (output/'stream-proof.log').write_text(probe.stdout+probe.stderr);assert probe.returncode==0,probe.stdout+probe.stderr
    checks.append('escaped braces/quotes and exact one-byte first-object stopping are independently verified')
    result=dict(status='passed',check_count=len(checks),checks=checks,synthetic_only=True,actual_parent_access=False)
    (output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n');return result


def probe_stream(output):
    sys.path.insert(0,str(ROOT/'src'))
    from clarify_video.studio_natural_selection import _first_row
    row=dict(source_video_id='synthetic',nested=[dict(note='escaped \" brace } [ and backslash \\')])
    prefix=b'{"status":"complete","rows":[';encoded=json.dumps(row).encode();first=prefix+encoded
    class FirstObjectOnly:
        position=0
        def read(self,n):
            assert n==1,'Buffered or oversized read'
            assert self.position<len(first),'Reader attempted to consume a second record'
            result=first[self.position:self.position+1];self.position+=1;return result
    stream=FirstObjectOnly();assert _first_row(stream)==row and stream.position==len(first)
    for content in [b'{"status":"partial","rows":[{}',b' '*4097,prefix+b'{'*131073]:
        import io
        try:_first_row(io.BytesIO(content))
        except ValueError:pass
        else:raise AssertionError('Unsupported or unbounded header/row accepted')
    output.write_text(json.dumps(dict(status='passed',one_byte_reads=True,stopped_at_first_object=True))+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--probe-stream',action='store_true')
    args=p.parse_args()
    if args.probe_stream:probe_stream(args.output.resolve())
    else:print(json.dumps(run(args.output.resolve()),indent=2))
