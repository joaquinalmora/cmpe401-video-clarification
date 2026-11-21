"""Compare a chosen pixel rectangle in two upright, same-sized screen recordings."""
import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import compare


@dataclass(frozen=True)
class Region:
    x: int
    y: int
    width: int
    height: int


def parse_region(text):
    try:
        x, y, width, height = map(int, text.split(','))
    except ValueError:
        raise argparse.ArgumentTypeError('Region must contain four integers: X,Y,W,H.') from None
    if min(x, y) < 0 or min(width, height) <= 0:
        raise argparse.ArgumentTypeError('Region needs a nonnegative origin and positive dimensions.')
    return Region(x, y, width, height)


def original_metadata(path):
    # Use the same MP4, duration and file-size checks as the frozen whole-screen command.
    _, meta = compare.decode(path)
    details = subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
        'stream=sample_aspect_ratio:stream_side_data=rotation', '-of', 'json', str(path)])
    stream = json.loads(details)['streams'][0]
    rotation = any(s.get('rotation', 0) % 360 for s in stream.get('side_data_list', []))
    if rotation or stream.get('sample_aspect_ratio') not in (None, 'N/A', '0:1', '1:1'):
        raise ValueError('Region coordinates require upright video with square pixels.')
    return meta


def write_region_proxy(source, target, region):
    # Crop original pixels before spatial downsampling. Lossless RGB avoids introducing
    # a second round of lossy compression around the very detail a user selected.
    filters = (f'fps={compare.RATE},format=rgb24,'
               f'crop={region.width}:{region.height}:{region.x}:{region.y}:exact=1,'
               f'scale={compare.WIDTH}:{compare.HEIGHT}:flags=area,setsar=1')
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-threads', '2', '-i', str(source),
                    '-map', '0:v:0', '-an', '-filter_threads', '1', '-vf', filters,
                    '-c:v', 'libx264rgb', '-crf', '0', '-preset', 'ultrafast', '-threads', '2',
                    str(target)], check=True)


def annotate_report(path, region, size):
    width, height = size
    style = f"""
.region-frame {{position:relative}}
.region-frame video {{aspect-ratio:{width}/{height}}}
.region-outline {{position:absolute;pointer-events:none;
left:{100*region.x/width:.6f}%;top:{100*region.y/height:.6f}%;
width:{100*region.width/width:.6f}%;height:{100*region.height/height:.6f}%;
outline:2px solid #ffac34;box-shadow:0 0 0 3px #2f2416}}
.region-note {{margin-top:14px;font-size:14px}}
"""
    note = (f'<p class="region-note"><strong>Compared area</strong> &nbsp; {region.width} × '
            f'{region.height} pixels, starting at ({region.x}, {region.y}) from the top left '
            f'of each {width} × {height} recording. The outline marks the area in each player.</p>')
    page = path.read_text()
    page = page.replace('</style>', style + '</style>', 1)
    page = page.replace('<div class="players">', note + '\n<div class="players">', 1)
    page = page.replace('<video id=', '<div class="region-frame"><video id=')
    page = page.replace('</video>', '</video><span class="region-outline" aria-hidden="true"></span></div>')
    page = page.replace('The stable screens matched in sequence across these recordings.',
                        'The selected area matched across the stable holds in both recordings.')
    path.write_text(page)


def compare_region(paths, region, output, attempt):
    if any(p in (output / 'report.html', output / 'result.json') for p in paths):
        raise ValueError('Choose an output directory distinct from the inputs.')
    metadata = [original_metadata(p) for p in paths]
    size = metadata[0]['size']
    if size != metadata[1]['size']:
        raise ValueError('Region comparison requires the same pixel dimensions in both recordings.')
    if region.x + region.width > size[0] or region.y + region.height > size[1]:
        raise ValueError(f'Region lies outside the {size[0]} × {size[1]} frame.')
    with TemporaryDirectory(prefix='screen-region-') as tmp:
        scratch = Path(tmp)
        crops = [scratch / name for name in ('a.mp4', 'b.mp4')]
        for source, crop in zip(paths, crops):
            write_region_proxy(source, crop, region)
        command = [sys.executable, '-B', str(compare.HERE / 'compare.py'), *map(str, crops),
                   '--out', str(scratch)]
        if attempt is not None:
            command.extend(['--attempt', str(attempt)])
        proc = subprocess.run(command, text=True, capture_output=True)
        if proc.returncode:
            raise ValueError(proc.stderr.strip())
        result = json.loads((scratch / 'result.json').read_text())
    result['inputs'] = metadata
    result['region'] = {**asdict(region), 'units': 'original_frame_pixels', 'origin': 'top_left'}
    compare.make_report(output, result, paths)
    annotate_report(output / 'report.html', region, size)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--region', type=parse_region, required=True, metavar='X,Y,W,H')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--attempt', type=int, help='Choose a numbered clarification option.')
    args = parser.parse_args()
    try:
        result = compare_region([args.reference.resolve(), args.candidate.resolve()], args.region,
                                args.out.resolve(), args.attempt)
        print(f'{result["status"]}: {args.out / "report.html"}')
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f'Region comparison failed: {error}\n')


if __name__ == '__main__':
    main()
