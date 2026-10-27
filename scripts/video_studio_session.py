"""Local JSON CLI for pure target-free studio session traces."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import load_json,write_json
from clarify_video import studio_session as session


def permitted(path):
    if 'Confidential' in path.parts:raise ValueError('Confidential lexical path forbidden')
    path=path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT/'outputs'):raise ValueError('Implementation outputs only')
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('start');p.add_argument('--prediction',type=Path,required=True);p.add_argument('--strategy',choices=session.STRATEGIES,default='recover_if_empty');p.add_argument('--max-recovery-calls',type=int,default=1);p.add_argument('--output',type=Path,required=True)
    for name in ['reply','recover','replay','cancel','finish','fail']:
        p=sub.add_parser(name);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
        if name=='reply':p.add_argument('--reply',choices=session.REPLIES,required=True)
        if name=='recover':p.add_argument('--prediction',type=Path,required=True)
        if name=='fail':p.add_argument('--reason',required=True)
    a=parser.parse_args();output=permitted(a.output)
    if output.exists():raise ValueError('Fresh output required')
    if a.command=='start':result=session.start(load_json(permitted(a.prediction)),a.strategy,a.max_recovery_calls)
    else:
        trace=load_json(permitted(a.input))
        if a.command=='reply':result=session.respond(trace,a.reply)
        elif a.command=='recover':result=session.recover(trace,load_json(permitted(a.prediction)))
        elif a.command=='cancel':result=session.cancel(trace)
        elif a.command=='finish':result=session.finish(trace)
        elif a.command=='fail':result=session.fail_recovery(trace,a.reason)
        else:result=dict(status='verified',state=session.replay(trace),events=len(trace['events']))
    write_json(output,result);print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
