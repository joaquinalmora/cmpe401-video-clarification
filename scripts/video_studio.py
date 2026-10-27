"""Prepare, serve and verify the local video-search studio."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if '--worker' in sys.argv:
        parser.add_argument('--worker', action='store_true')
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--stop-at', type=float, required=True)
        args = parser.parse_args()
        from clarify_video.studio_runtime import worker
        worker(args.output, args.stop_at)
        return
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ['prepare', 'demo']:
        command = sub.add_parser(name)
        command.add_argument('--output', type=Path, required=True)
        command.add_argument('--mode', choices=['synthetic', 'live'], default='synthetic')
        command.add_argument('--video', type=Path)
        command.add_argument('--fixture-scenario', choices=['normal', 'slow', 'failure', 'empty'], default='normal')
        command.add_argument('--fixture-delay', type=float, default=.2)
        if name == 'demo':
            command.add_argument('--port', type=int, default=4018)
    command = sub.add_parser('activate')
    command.add_argument('--prepared', type=Path, required=True)
    command.add_argument('--instruction', required=True)
    command.add_argument('--hard-stop-at', required=True)
    command = sub.add_parser('serve')
    command.add_argument('--prepared', type=Path, required=True)
    command.add_argument('--port', type=int, default=4018)
    command.add_argument('--ready-file', type=Path)
    command.add_argument('--transport', choices=['tcp', 'stdio'], default='tcp')
    command = sub.add_parser('stage')
    command.add_argument('--prepared', type=Path, required=True)
    command.add_argument('--output', type=Path, required=True)
    command.add_argument('--request', type=Path, required=True)
    command = sub.add_parser('verify')
    command.add_argument('--prepared', type=Path, required=True)
    args = parser.parse_args()
    from clarify_video import studio_runtime as runtime
    if args.command in ['prepare', 'demo']:
        if args.command == 'demo' and args.mode != 'synthetic':
            raise ValueError('Live processing needs separate prepare/freeze/activate, not an implicit demo activation')
        result = runtime.prepare(args.output, args.mode, args.video, args.fixture_scenario, args.fixture_delay)
        if args.command == 'demo':
            from clarify_video.studio_server import serve
            serve(args.output, args.port)
            return
    elif args.command == 'activate':
        result = runtime.activate(args.prepared, args.instruction, args.hard_stop_at)
    elif args.command == 'serve':
        from clarify_video.studio_server import serve
        serve(args.prepared, args.port, args.ready_file, args.transport)
        return
    elif args.command == 'stage':
        result = runtime.run_stage(args.prepared, args.output, args.request)
        if result['status'] != 'complete':
            print(json.dumps(result))
            raise SystemExit(1)
    else:
        result = runtime.verify(args.prepared)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
