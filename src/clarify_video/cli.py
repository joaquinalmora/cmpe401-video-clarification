import argparse
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description='CMPE 401 video localization and clarification pilot')
    sub=parser.add_subparsers(dest='command',required=True)
    setup=sub.add_parser('bootstrap',help='Download and verify the pinned baseline and encoder')
    setup.add_argument('--reuse',type=Path,help='Reuse the previous temporary pilot assets')
    sample=sub.add_parser('prepare',help='Select a fixed validation sample before inference')
    sample.add_argument('--count',type=int,default=30)
    sample.add_argument('--seed',type=int,default=401)
    sub.add_parser('fetch-videos',help='Download only selected clips, max 750 MB')
    sub.add_parser('baseline',help='Evaluate the unchanged pretrained model')
    sub.add_parser('build-review',help='Create thumbnails and the local review page')
    sub.add_parser('test',help='Run the project regression tests')
    sub.add_parser('analyze',help='Diagnose baseline ranking and missing-candidate errors')
    build=sub.add_parser('build-clarification',help='Prepare review files without starting a server')
    build.add_argument('--set',choices=['draft-v1','retry-v2'],default='draft-v1',dest='review_set')
    clarification=sub.add_parser('review-clarification',help='Open the local human-validation exercise')
    clarification.add_argument('--port',type=int,default=4012)
    clarification.add_argument('--set',choices=['draft-v1','retry-v2'],default='draft-v1',dest='review_set')
    train=sub.add_parser('train-pilot',help='Run a bounded official-train-only CPU adaptation experiment')
    train.add_argument('--name',default='cpu-adaptation-v1')
    train.add_argument('--train-count',type=int,default=16)
    train.add_argument('--dev-count',type=int,default=8)
    train.add_argument('--epochs',type=int,default=5)
    train.add_argument('--seed',type=int,default=401)
    train.add_argument('--learning-rate',type=float,default=1e-5)
    server=sub.add_parser('serve',help='Serve the review page on localhost')
    server.add_argument('--port',type=int,default=4010)
    predict=sub.add_parser('predict',help='Locate a query in a local clip up to 150 seconds')
    predict.add_argument('--video',type=Path,required=True)
    predict.add_argument('--query',required=True)
    predict.add_argument('--checkpoint',type=Path,help='Use an adapted best.pt or final.pt; default is the unchanged released baseline')
    sub.add_parser('build-interaction',help='Select fresh videos, retrieve candidates, and build the next pilot')
    interaction=sub.add_parser('serve-interaction',help='Serve the fresh retrieved-candidate pilot')
    interaction.add_argument('--port',type=int,default=4013)
    analysis=sub.add_parser('analyze-interaction',help='Compare fixed policies using a human pilot export')
    analysis.add_argument('--answers',type=Path,required=True)
    collect=sub.add_parser('collect-policy',help='Collect a bounded source-disjoint oracle-opportunity dataset')
    collect.add_argument('--name',default='policy-oracle-v1')
    collect.add_argument('--train-count',type=int,default=200)
    collect.add_argument('--dev-count',type=int,default=50)
    collect.add_argument('--seed',type=int,default=403)
    policy=sub.add_parser('train-policy',help='Fit a small policy after the recorded training-data audit')
    policy.add_argument('--name',default='policy-oracle-v1')
    decision=sub.add_parser('decide-policy',help='Apply a saved policy to a compatible localizer prediction JSON')
    decision.add_argument('--prediction',type=Path,required=True)
    decision.add_argument('--model',type=Path,default=Path('outputs/policy-oracle-v1/policy.json'))
    args=parser.parse_args()
    if args.command=='test':
        import unittest
        from .data import ROOT
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(0 if result.wasSuccessful() else 1)
    elif args.command=='decide-policy':
        from .policy import apply_policy
        print(json.dumps(apply_policy(json.loads(args.model.read_text()),json.loads(args.prediction.read_text())),indent=2))
    elif args.command=='collect-policy':
        from .policy import collect_policy
        collect_policy(args.name,args.train_count,args.dev_count,args.seed)
    elif args.command=='train-policy':
        from .policy import train_policy
        train_policy(args.name)
    elif args.command=='build-interaction':
        from .interaction import build_interaction
        print(build_interaction())
    elif args.command=='serve-interaction':
        from .interaction import serve_interaction
        serve_interaction(args.port)
    elif args.command=='analyze-interaction':
        from .interaction import analyze_interaction
        print(json.dumps(analyze_interaction(args.answers),indent=2))
    elif args.command=='build-clarification':
        from .clarification import build_clarification
        print(build_clarification(args.review_set))
    elif args.command=='review-clarification':
        from .clarification import serve_clarification
        serve_clarification(args.port,args.review_set)
    elif args.command=='analyze':
        from .experiments import analyze_baseline
        print(json.dumps(analyze_baseline()['counts'],indent=2))
    elif args.command=='train-pilot':
        from .training import run_training
        run_training(args.name,args.train_count,args.dev_count,args.epochs,args.seed,args.learning_rate)
    elif args.command=='bootstrap':
        from .data import bootstrap
        bootstrap(args.reuse)
    elif args.command=='prepare':
        from .data import prepare
        manifest=prepare(args.count,args.seed)
        print(f'Selected {manifest["count"]} queries. No predictions used in sampling.')
    elif args.command=='fetch-videos':
        from .data import fetch_videos
        fetch_videos()
    elif args.command=='baseline':
        from .inference import run_pilot
        run_pilot()
    elif args.command=='build-review':
        from .review import build_review
        print(build_review())
    elif args.command=='serve':
        from .review import serve
        serve(args.port)
    elif args.command=='predict':
        from .inference import Localizer
        print(json.dumps(Localizer(args.checkpoint).predict(args.video,args.query),indent=2))


if __name__=='__main__':
    main()
