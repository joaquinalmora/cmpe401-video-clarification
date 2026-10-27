"""Explain a synthetic finite-hypothesis one-question decision using stdlib only."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from clarify_video.question_value import REPLIES, plan


def permitted(path):
    if 'Confidential' in path.parts: raise ValueError('Confidential paths are forbidden')
    resolved = path.resolve()
    if 'Confidential' in resolved.parts or not resolved.is_relative_to(ROOT/'outputs'):
        raise ValueError('Paths must be under implementation outputs')
    return resolved


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError('Nonfinite JSON constant: ' + value)

    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--reply', choices=REPLIES)
    args = parser.parse_args()
    source, output = permitted(args.input), permitted(args.output)
    if output.exists(): raise ValueError('Output must be fresh')
    raw = source.read_bytes()
    method = strict_json(raw)
    result = plan(method)
    result['input_sha256'] = hashlib.sha256(raw).hexdigest()
    if args.reply is not None:
        result['chosen_reply'] = result['reply_decisions'][args.reply]
        result['chosen_reply_name'] = args.reply
    encoded = json.dumps(result, indent=2, allow_nan=False)+'\n'
    with output.open('x') as stream: stream.write(encoded)
    print(encoded, end='')


if __name__ == '__main__':
    main()
