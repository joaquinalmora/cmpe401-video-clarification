"""Analyze one explicitly supplied export; all outputs are fresh, aggregate-only files."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from clarify_video.human_study import ROOT, NAME, validate_export
from clarify_video.human_v3_analysis import analyze, sha

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--answers',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    for option in ['payload','manifest','collection']:parser.add_argument('--'+option,type=Path)
    parser.add_argument('--preparation',type=Path)
    parser.add_argument('--synthetic-fixture',action='store_true')
    args=parser.parse_args()
    if args.output.exists():raise ValueError('Output already exists')
    answers=json.loads(args.answers.read_bytes());export_hash=sha(args.answers)
    explicit=[args.payload,args.manifest,args.collection]
    if any(explicit) and not all(explicit):parser.error('Supply payload, manifest and collection together')
    if args.synthetic_fixture and not all(explicit):parser.error('Synthetic mode requires explicit fixture paths')
    if not args.synthetic_fixture and answers.get('label_source')!='human_manual_review':raise ValueError('Actual human export required')
    payload_path=args.payload or ROOT/'outputs'/NAME/'site/data.json'
    payload=json.loads(payload_path.read_bytes())
    validate_export(answers,payload,allow_qa=args.synthetic_fixture)
    manifest_path=args.manifest or ROOT/'reports'/NAME/'manifest.json'
    collection_path=args.collection or ROOT/'reports'/NAME/'collection.json'
    manifest=json.loads(manifest_path.read_bytes());collection=json.loads(collection_path.read_bytes())
    preparation_path=args.preparation or (None if args.synthetic_fixture else ROOT/'reports'/NAME/'preparation.json')
    if preparation_path is not None:
        preparation=json.loads(preparation_path.read_bytes())
        for key,path in [('manifest_sha256',manifest_path),('collection_sha256',collection_path),('public_payload_sha256',payload_path)]:
            if preparation[key]!=sha(path):raise ValueError('Frozen preparation mismatch: '+key)
        if preparation['revision']!=payload['revision']:raise ValueError('Frozen preparation revision mismatch')
    code=[Path(__file__),ROOT/'src/clarify_video/human_v3_analysis.py',ROOT/'src/clarify_video/human_study.py',ROOT/'src/clarify_video/metrics.py']
    provenance=dict(export_sha256=export_hash,payload_revision=payload['revision'],payload_sha256=sha(payload_path),manifest_sha256=sha(manifest_path),collection_sha256=sha(collection_path),code_sha256={str(p.relative_to(ROOT)):sha(p) for p in code})
    if preparation_path is not None:provenance['preparation_sha256']=sha(preparation_path)
    report=analyze(answers,payload,manifest,collection,provenance,args.synthetic_fixture)
    if sha(args.answers)!=export_hash:raise ValueError('Input changed during analysis')
    with args.output.open('x') as output:json.dump(report,output,indent=2,allow_nan=False);output.write('\n')
    print('Wrote aggregate analysis: '+str(args.output))
if __name__=='__main__':main()
