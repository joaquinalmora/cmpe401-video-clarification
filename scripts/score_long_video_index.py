"""Score recorded global embeddings without running CLIP or a localizer."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from long_video import artifact, load
from clarify_video.long_video_index import score


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=artifact(args.output)
    if output.exists():raise ValueError('Fresh index output required')
    result=score(load(args.input))
    with output.open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps(dict(status='scored_recorded_features',windows=len(result['index']['entries']),real_encoder_calls=0)))


if __name__=='__main__':main()
