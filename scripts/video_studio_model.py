"""One local bounded studio predictor request; no implicit model execution."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from preflight_intent_audit import load_json
from clarify_video.studio_model import permitted,run_request


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--request',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--stop-at',type=float)
    a=p.parse_args();request=load_json(permitted(a.request));output=permitted(a.output)
    result=run_request(request,output,a.stop_at if a.stop_at is not None else time.time()+120)
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
