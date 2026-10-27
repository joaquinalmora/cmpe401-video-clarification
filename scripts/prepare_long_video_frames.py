"""Prepare a declared coarse RGB frame grid without loading an ML encoder."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from prepare_long_video_media import artifact, digest, unique

RECIPE = ('fps=30:start_time=0:round=near,trim=end_frame=9000,setpts=N/(30*TB),'
          'showinfo@canonical,select=not(mod(n\\,60)),'
          "scale=w='if(gte(iw,ih),-2,224)':h='if(gte(iw,ih),224,-2)':flags=bicubic,"
          'crop=224:224,format=rgb24,showinfo@selected')


def prepare(input_path, source, output, seconds_cap=90):
    began = time.monotonic()
    if not math.isfinite(seconds_cap) or not 0 < seconds_cap <= 90:
        raise ValueError('Frame preparation cap must be in (0,90] seconds')
    input_path, source, output = map(artifact, (input_path, source, output))
    if output.exists():
        raise ValueError('Fresh frame output required')
    raw_request = input_path.read_bytes()
    request = json.loads(raw_request, object_pairs_hook=unique)
    if (not isinstance(request, dict) or set(request) != {'source_id', 'video_sha256', 'duration'} or
        not isinstance(request['source_id'], str) or not request['source_id'].strip() or len(request['source_id']) > 200 or
        not isinstance(request['video_sha256'], str) or not re.fullmatch('[0-9a-f]{64}', request['video_sha256']) or
        isinstance(request['duration'], bool) or request['duration'] != 300):
        raise ValueError('Exact source identity and300-second frame request required')
    if source.suffix.lower() != '.mp4' or not 0 < source.stat().st_size <= 200_000_000:
        raise ValueError('Bounded local MP4 source required')
    source_sha = digest(source)
    if source_sha != request['video_sha256']:
        raise ValueError('Source bytes differ from the frame request')
    ffmpeg, ffprobe = [Path(shutil.which(name) or name).resolve(strict=True) for name in ['ffmpeg', 'ffprobe']]
    binaries = {str(path): digest(path) for path in [ffmpeg, ffprobe]}
    commands = []

    def remaining():
        value = seconds_cap - (time.monotonic() - began)
        if value <= 0:
            raise TimeoutError('Whole coarse-frame preparation deadline')
        return value

    probe_command = [str(ffprobe), '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-select_streams', 'v:0', '-show_entries', 'stream=duration,start_time,width,height', '-of', 'json', str(source)]
    commands.append(probe_command)
    metadata = json.loads(subprocess.run(probe_command, capture_output=True, check=True, timeout=remaining()).stdout)
    stream = metadata['streams'][0]
    duration = float(stream['duration'])
    if (not math.isfinite(duration) or abs(duration - 300) > 1e-6 or
        abs(float(stream['start_time'])) > 1e-6 or stream['width'] > 1920 or stream['height'] > 1080):
        raise ValueError('Source presentation extent/dimensions do not match the frame recipe')
    remaining()
    output.mkdir(parents=True)
    raw_path = output / 'frames.rgb'
    manifest = dict(scope='long-video-coarse-rgb-v1', status='preparing',
        source_id=request['source_id'], source_path=str(source), source_sha256=source_sha,
        source_duration=duration, request_sha256=hashlib.sha256(raw_request).hexdigest(),
        input_path=str(input_path), executable_sha256=binaries, commands=commands,
        recipe=RECIPE, raw_path=str(raw_path), width=224, height=224, pixel_format='rgb24',
        expected_frames=150, frame_count=None, canonical_frame_count=None, frame_times=[],
        seconds_cap=seconds_cap, real_model_calls=0, real_encoder_calls=0,
        coordinator_requests_completed=0, quality_scoring=False,
        transformation='Declared CFR30 normalization, two-second selection and bicubic RGB224 center crop; not lossless or neutral')
    error = None
    try:
        command = [str(ffmpeg), '-v', 'info', '-nostdin', '-threads', '1', '-protocol_whitelist', 'file,pipe',
            '-i', str(source), '-map', '0:v:0', '-vf', RECIPE, '-an', '-fps_mode', 'passthrough', '-c:v', 'rawvideo',
            '-threads', '1', '-filter_threads', '1', '-filter_complex_threads', '1', '-pix_fmt', 'rgb24',
            '-f', 'rawvideo', '-n', str(raw_path)]
        commands.append(command)
        result = subprocess.run(command, capture_output=True, timeout=remaining())
        (output / 'decode.log').write_bytes(result.stderr)
        result.check_returncode()
        log = result.stderr.decode(errors='replace')
        records = {}
        for name in ['canonical', 'selected']:
            records[name] = [(int(number), float(timestamp)) for number, timestamp in re.findall(
                r'\[showinfo@' + name + r'\s+[^\]]*\][^\n]*?\bn:\s*(\d+)\s+pts:\s*-?\d+\s+pts_time:\s*([0-9.eE+\-]+)', log)]
        if len(records['canonical']) != 9000 or any(number != i or abs(timestamp - i / 30) > .001
            for i, (number, timestamp) in enumerate(records['canonical'])):
            raise ValueError('Normalized timeline is not exactly9000 CFR30 presentation frames')
        if records['selected'] != [(i, 2 * i) for i in range(150)]:
            raise ValueError('Selected presentation frame grid differs from0,2,...,298')
        if raw_path.stat().st_size != 150 * 224 * 224 * 3:
            raise ValueError('Raw selected RGB byte count differs')
        raw_sha = digest(raw_path)
        if input_path.read_bytes() != raw_request or digest(source) != source_sha:
            raise ValueError('Source or frame request changed during preparation')
        if any(digest(Path(path)) != sha for path, sha in binaries.items()):
            raise ValueError('Frame preparation executable changed')
        if digest(raw_path) != raw_sha:
            raise ValueError('Raw frame bytes changed before sealing')
        remaining()
        manifest.update(status='complete', raw_sha256=raw_sha, raw_bytes=raw_path.stat().st_size,
            frame_count=150, canonical_frame_count=9000, frame_times=[2 * i for i in range(150)],
            normalized_first_pts=records['canonical'][0][1],
            normalized_last_pts=records['canonical'][-1][1], normalized_presentation_extent=300,
            decode_log_sha256=digest(output / 'decode.log'))
    except Exception as problem:
        error = problem
        manifest.update(status='failed', error=dict(type=type(problem).__name__, reason=str(problem)))
        if isinstance(problem, subprocess.TimeoutExpired) and problem.stderr:
            (output / 'decode-timeout.log').write_bytes(problem.stderr)
    finally:
        manifest['wall_seconds'] = time.monotonic() - began
        with (output / 'manifest.json').open('x') as target:
            json.dump(manifest, target, indent=2, allow_nan=False)
            target.write('\n')
    if error is not None:
        raise error
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seconds-cap', type=float, default=90)
    args = parser.parse_args()
    value = prepare(args.input, args.source, args.output, args.seconds_cap)
    print(json.dumps(dict(status=value['status'], frame_count=value['frame_count'],
                         wall_seconds=value['wall_seconds'], real_encoder_calls=0)))
