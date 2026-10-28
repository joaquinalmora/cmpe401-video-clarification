"""JSON interface for the M4 NLQ prefix study; never runs a model, download or network call.

schema-report (aggregate only) -> prepare -> plan -> lock -> score, each into a fresh directory under outputs/.
Each stage verifies the hashes recorded by its predecessor before reading on.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clarify_video import nlq_study


def readable(path):
    if 'Confidential' in path.resolve().parts:
        raise ValueError('Confidential path forbidden')
    return path.resolve()


def fresh(path):
    path = readable(path)
    if not path.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Implementation outputs only')
    path.mkdir(parents=True, exist_ok=False)
    return path


def unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate JSON field: ' + key)
        value[key] = item
    return value


def refuse_constant(name):
    raise ValueError('Nonfinite JSON number: ' + name)


def load(path, expected=None):
    raw = readable(path).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError('Input hash differs from its recorded binding: ' + str(path))
    return json.loads(raw, object_pairs_hook=unique, parse_constant=refuse_constant), digest


def save(directory, name, value):
    path = directory / name
    with path.open('x') as stream:
        json.dump(value, stream, indent=1, allow_nan=False)
        stream.write('\n')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tokenizer(directory):
    """The vendored CLIP BPE tokenizer, loaded by file path so PyTorch is never imported."""
    directory = readable(directory)
    source, vocab = directory / 'simple_tokenizer.py', directory / 'bpe_simple_vocab_16e6.txt.gz'
    spec = importlib.util.spec_from_file_location('cmpe401_clip_simple_tokenizer', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    encoder = module.SimpleTokenizer(bpe_path=str(vocab))
    identity = dict(simple_tokenizer_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    bpe_vocab_sha256=hashlib.sha256(vocab.read_bytes()).hexdigest(),
                    packages={name: importlib.metadata.version(name) for name in ['ftfy', 'regex']})
    return (lambda text: len(encoder.encode(text))), identity


def frozen(prepared):
    freeze, digest = load(prepared / 'freeze.json')
    if freeze['status'] != 'eligible_cohort_frozen':
        raise ValueError('Prepared cohort is closed: ' + freeze['status'])
    manifest, _ = load(prepared / 'method-manifest.json', freeze['method_manifest_sha256'])
    return freeze, digest, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    command = commands.add_parser('schema-report')
    command.add_argument('--annotations', type=Path, required=True)
    command.add_argument('--tokenizer-dir', type=Path, required=True)
    command.add_argument('--output', type=Path, required=True)
    command = commands.add_parser('prepare')
    command.add_argument('--annotations', type=Path, required=True)
    command.add_argument('--tokenizer-dir', type=Path, required=True)
    command.add_argument('--release', required=True)
    command.add_argument('--exclusions', type=Path, required=True)
    command.add_argument('--output', type=Path, required=True)
    for name in ['plan', 'lock', 'score']:
        command = commands.add_parser(name)
        command.add_argument('--prepared', type=Path, required=True)
        command.add_argument('--output', type=Path, required=True)
        if name != 'plan':
            command.add_argument('--plan', type=Path, required=True)
        if name == 'score':
            command.add_argument('--lock', type=Path, required=True)
            command.add_argument('--scorer-input', type=Path, required=True)
        else:
            command.add_argument('--input', type=Path, required=True)
    command = commands.add_parser('download-plan')
    command.add_argument('--prepared', type=Path)
    command.add_argument('--release', required=True)
    command.add_argument('--profile', required=True)
    command.add_argument('--directory', default='data/ego4d')
    command.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    if args.command == 'download-plan':
        manifest = frozen(args.prepared)[2] if args.prepared else None
        output = fresh(args.output)
        uid_file = output / 'clip-uids.txt'
        result = nlq_study.download_plan(manifest, args.release, args.profile, args.directory, uid_file)
        if result['clip_uids']:
            with uid_file.open('x') as stream:
                stream.write('\n'.join(result['clip_uids']) + '\n')
            result['clip_uid_file_sha256'] = hashlib.sha256(uid_file.read_bytes()).hexdigest()
        save(output, 'commands.json', result)
        print(json.dumps(dict(status='written', output=str(output), executed=False)))
        return
    if args.command == 'schema-report':
        release, digest = load(args.annotations)
        count_tokens, _ = tokenizer(args.tokenizer_dir)
        result = nlq_study.schema_report(release, digest, count_tokens)
        output = fresh(args.output)
        save(output, 'schema-report.json', result)
        print(json.dumps(dict(status='written', output=str(output), real_model_calls=0)))
        return
    if args.command == 'prepare':
        release, digest = load(args.annotations)
        excluded, _ = load(args.exclusions)
        count_tokens, identity = tokenizer(args.tokenizer_dir)
        result = nlq_study.prepare(release, digest, args.release, excluded, count_tokens, identity)
        output = fresh(args.output)
        freeze = result['freeze']
        for key, name in [('screening', 'screening.json'), ('manifest', 'method-manifest.json'),
                          ('scorer', 'scorer-input.json')]:
            if key in result:
                freeze[{'screening': 'screening_file_sha256', 'manifest': 'method_manifest_sha256',
                        'scorer': 'scorer_input_sha256'}[key]] = save(output, name, result[key])
        save(output, 'freeze.json', freeze)
        print(json.dumps(dict(status=freeze['status'], output=str(output), real_model_calls=0)))
        return
    freeze, freeze_digest, manifest = frozen(args.prepared)
    if args.command == 'plan':
        inputs, digest = load(args.input)
        result = nlq_study.plan(manifest, freeze_digest, inputs)
        output = fresh(args.output)
        save(output, 'plan.json', result | dict(plan_input_sha256=digest))
    else:
        plan_value, plan_digest = load(args.plan / 'plan.json')
        # The plan binds the whole freeze file, so its scorer-input hash cannot be swapped later.
        if plan_value['freeze_sha256'] != freeze_digest:
            raise ValueError('Plan does not bind this freeze')
        if args.command == 'lock':
            inputs, digest = load(args.input)
            result = nlq_study.lock(plan_value, plan_digest, inputs)
            output = fresh(args.output)
            save(output, 'lock.json', result | dict(lock_input_sha256=digest))
        else:
            lock_value, lock_digest = load(args.lock / 'lock.json')
            if lock_value['plan_sha256'] != plan_digest:
                raise ValueError('Lock does not bind this plan')
            # The scorer input opens only after the lock and plan bindings are verified.
            scorer, _ = load(args.scorer_input, freeze['scorer_input_sha256'])
            result = nlq_study.score(lock_value, scorer)
            output = fresh(args.output)
            save(output, 'score.json', result | dict(lock_sha256=lock_digest, plan_sha256=plan_digest,
                                                     scorer_input_sha256=freeze['scorer_input_sha256']))
    print(json.dumps(dict(status='written', output=str(output), real_model_calls=0)))


if __name__ == '__main__':
    main()
