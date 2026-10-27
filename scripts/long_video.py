"""JSON interface for the pure long-video coordinator; never runs a model."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clarify_video import long_video


def artifact(path):
    if 'Confidential' in path.parts:
        raise ValueError('Confidential path forbidden')
    path = path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Implementation outputs only')
    return path


def unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate JSON field: ' + key)
        value[key] = item
    return value


def load(path):
    return json.loads(artifact(path).read_text(), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ['plan', 'transition', 'replay']:
        command = commands.add_parser(name)
        command.add_argument('--input', type=Path, required=True)
        command.add_argument('--output', type=Path, required=True)
        if name == 'transition':
            command.add_argument('--event', choices=['claim', 'result', 'reply', 'fail', 'cancel', 'finish'], required=True)
            command.add_argument('--payload', type=Path, required=True)
    args = parser.parse_args()
    output = artifact(args.output)
    if output.exists():
        raise ValueError('Fresh output required')
    value = load(args.input)
    if args.command == 'plan':
        result = long_video.plan(value)
    elif args.command == 'transition':
        result = long_video.transition(value, args.event, load(args.payload))
    else:
        result = dict(status='verified', state=long_video.replay(value), real_model_calls=0,
                      real_encoder_calls=0, claim='Recorded coordinator decisions, not model reproduction')
    with output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(status='written', output=str(output), real_model_calls=0)))


if __name__ == '__main__':
    main()
