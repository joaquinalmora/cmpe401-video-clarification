"""Prepare exact bounded windows; no index, retrieval, targets or quality score."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from clarify_video.long_video import replay


def artifact(path):
    if 'Confidential' in path.parts:
        raise ValueError('Confidential path forbidden')
    path = path.resolve()
    if 'Confidential' in path.parts or not path.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Implementation outputs only')
    return path


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate JSON field: ' + key)
        value[key] = item
    return value


def prepare(plan_path, source, output, seconds_cap=90):
    began = time.monotonic()
    if not math.isfinite(seconds_cap) or not 0 < seconds_cap <= 90:
        raise ValueError('Preparation cap must be in (0,90] seconds')
    commands = []

    def remaining():
        seconds = seconds_cap - (time.monotonic() - began)
        if seconds <= 0:
            raise TimeoutError('Whole media-preparation deadline')
        return seconds

    def execute(command):
        commands.append(command)
        return subprocess.run(command, capture_output=True, check=True, timeout=remaining()).stdout

    plan_path, source, output = map(artifact, (plan_path, source, output))
    if output.exists():
        raise ValueError('Fresh media output required')
    plan_bytes = plan_path.read_bytes()
    trace = json.loads(plan_bytes, object_pairs_hook=unique)
    state = replay(trace)
    if trace['events'] or state['status'] != 'ready':
        raise ValueError('An event-free frozen coordinator plan is required')
    if source.suffix.lower() != '.mp4' or not 0 < source.stat().st_size <= 200_000_000:
        raise ValueError('Bounded local MP4 source required')
    original_sha = digest(source)
    if original_sha != trace['input']['video_sha256']:
        raise ValueError('Source bytes differ from the planned identity')
    ffmpeg, ffprobe = [Path(shutil.which(name) or name).resolve(strict=True) for name in ['ffmpeg', 'ffprobe']]
    binaries = {str(path): digest(path) for path in [ffmpeg, ffprobe]}
    metadata = json.loads(execute([str(ffprobe), '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-select_streams', 'v:0', '-show_entries', 'stream=duration,start_time,width,height', '-of', 'json', str(source)]))
    stream = metadata['streams'][0]
    duration = float(stream['duration'])
    if (not math.isfinite(duration) or abs(duration - trace['input']['duration']) > 1e-6 or
        abs(float(stream['start_time'])) > 1e-6 or stream['width'] > 1920 or stream['height'] > 1080):
        raise ValueError('Source presentation extent/dimensions do not match the supported plan')
    for request in state['requests']:
        length = request['region'][1] - request['region'][0]
        if abs(length * 30 - round(length * 30)) > 1e-6:
            raise ValueError('Exact CFR30 window extent required; no silent rounding')
    remaining()
    output.mkdir(parents=True)
    windows = [dict(window_id=r['window_id'], region=r['region'], request_sha256=r['request_sha256'],
                    status='not_attempted', path=str(output / f'window-{r["window_id"]}.mp4')) for r in state['requests']]
    manifest = dict(scope='long-video-window-media-v1', status='preparing',
                    plan_sha256=hashlib.sha256(plan_bytes).hexdigest(), source_path=str(source),
                    source_sha256=original_sha, source_duration=duration, windows=windows,
                    executable_sha256=binaries, commands=commands, seconds_cap=seconds_cap,
                    real_model_calls=0, real_encoder_calls=0, quality_scoring=False,
                    coordinator_requests_completed=0,
                    transformation='CFR30 H264 medium CRF18; re-encoded derivatives, not lossless originals')
    error = None
    try:
        for window in windows:
            window['status'] = 'preparing'
            start, end = window['region']
            execute([str(ffmpeg), '-v', 'error', '-nostdin', '-threads', '1', '-protocol_whitelist', 'file,pipe',
                '-i', str(source), '-vf', f'trim=start={start}:end={end},setpts=PTS-STARTPTS,fps=30',
                '-t', str(end-start), '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                '-threads', '1', '-filter_threads', '1', '-filter_complex_threads', '1',
                '-pix_fmt', 'yuv420p', '-movflags', '+faststart', window['path']])
            probe = json.loads(execute([str(ffprobe), '-v', 'error', '-threads', '1',
                '-select_streams', 'v:0', '-show_frames', '-show_entries',
                'stream=duration,start_time,r_frame_rate:frame=best_effort_timestamp_time', '-of', 'json', window['path']]))
            extent = probe['streams'][0]
            frames = probe['frames']
            count = round((end-start)*30)
            if (extent['r_frame_rate'] != '30/1' or abs(float(extent['start_time'])) > 1e-6 or
                abs(float(extent['duration'])-(end-start)) > 1e-6 or len(frames) != count or
                any(abs(float(frame['best_effort_timestamp_time'])-i/30) > 1e-6 for i, frame in enumerate(frames))):
                raise ValueError('Prepared presentation timestamps or frame extent differ')
            window.update(status='prepared', sha256=digest(Path(window['path'])),
                          decoded_duration=float(extent['duration']), decoded_frames=count,
                          first_pts=0, final_presentation_extent=end-start)
        if plan_path.read_bytes() != plan_bytes or digest(source) != original_sha:
            raise ValueError('Source or plan changed during preparation')
        if any(digest(Path(path)) != value for path, value in binaries.items()):
            raise ValueError('Preparation executable changed')
        for window in windows:
            if digest(Path(window['path'])) != window['sha256']:
                raise ValueError('Prepared derivative changed before sealing')
        remaining()
        manifest['status'] = 'complete'
    except Exception as problem:
        error = problem
        manifest.update(status='failed', error=dict(type=type(problem).__name__, reason=str(problem)))
        for window in windows:
            if window['status'] == 'preparing':
                window['status'] = 'failed'
    finally:
        manifest['wall_seconds'] = time.monotonic()-began
        with (output / 'manifest.json').open('x') as stream:
            json.dump(manifest, stream, indent=2, allow_nan=False)
            stream.write('\n')
    if error is not None:
        raise error
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seconds-cap', type=float, default=90)
    args = parser.parse_args()
    result = prepare(args.plan, args.source, args.output, args.seconds_cap)
    print(json.dumps(dict(status=result['status'], prepared_windows=len(result['windows']),
                          wall_seconds=result['wall_seconds'], real_model_calls=0)))
