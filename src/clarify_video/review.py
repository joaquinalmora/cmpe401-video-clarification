"""Build a local review page; human labels are exported separately."""
import functools
import http.server
import json
import re
import shutil
import subprocess
from pathlib import Path

from .data import ROOT, write_json


def parse_byte_range(header, size):
    match=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
    if not match or size <= 0 or not any(match.groups()):
        raise ValueError('Unsupported range')
    first,last=match.groups()
    if first:
        start=int(first)
        end=min(int(last),size-1) if last else size-1
    else:
        length=int(last)
        if length <= 0:
            raise ValueError('Empty suffix range')
        start,end=max(0,size-length),size-1
    if start>=size or end<start:
        raise ValueError('Unsatisfiable range')
    return start,end


class MediaHandler(http.server.SimpleHTTPRequestHandler):
    """Single byte-range responses let browsers seek without reading whole videos."""
    def send_head(self):
        path=Path(self.translate_path(self.path))
        self.remaining=None
        if not path.is_file():
            return super().send_head()
        try:
            source=path.open('rb')
        except OSError:
            self.send_error(404,'File not found')
            return None
        size=path.stat().st_size
        start,end=0,size-1
        header=self.headers.get('Range')
        if header:
            try:
                start,end=parse_byte_range(header,size)
            except ValueError:
                source.close()
                self.send_response(416)
                self.send_header('Content-Range',f'bytes */{size}')
                self.send_header('Content-Length','0')
                self.end_headers()
                return None
        self.send_response(206 if header else 200)
        self.send_header('Content-Type',self.guess_type(str(path)))
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Length',str(max(0,end-start+1)))
        if header:
            self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        source.seek(start)
        self.remaining=max(0,end-start+1)
        return source

    def copyfile(self,source,outputfile):
        if self.remaining is None:
            return super().copyfile(source,outputfile)
        remaining=self.remaining
        try:
            while remaining:
                chunk=source.read(min(1024*1024,remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining-=len(chunk)
        except (BrokenPipeError,ConnectionResetError):
            pass  # The browser may cancel a previous range when seeking again.


def build_review():
    report=json.loads((ROOT/'outputs/baseline.json').read_text())
    dest=ROOT/'outputs/review'
    dest.mkdir(parents=True,exist_ok=True)
    for source in (ROOT/'web').iterdir():
        if source.is_file():
            shutil.copy2(source,dest/source.name)
    rows=[]
    for result in report['rows']:
        row=dict(result)
        name=f'{row["vid"]}.mp4'
        video=ROOT/'data/videos'/name
        link=dest/'media'/name
        link.parent.mkdir(parents=True,exist_ok=True)
        if not link.exists():
            # Relative link survives moving the whole repository to Desktop.
            link.symlink_to(Path('../../../data/videos')/name)
        row['media_url']='media/'+name
        candidates=[]
        for candidate in row['candidates'][:3]:
            c=dict(candidate)
            thumb=f'thumbs/{row["qid"]}-{c["rank"]}.jpg'
            output=dest/thumb
            output.parent.mkdir(parents=True,exist_ok=True)
            if not output.exists():
                subprocess.run(['ffmpeg','-loglevel','error','-ss',str((c['start']+c['end'])/2),'-i',str(video),
                    '-frames:v','1','-vf','scale=480:-2','-q:v','4','-y',str(output)],check=True)
            c['thumbnail_url']=thumb
            candidates.append(c)
        row['candidates']=candidates
        rows.append(row)
    write_json(dest/'data.json',{'run_id':report['run_id'],'metrics':report['metrics'],'rows':rows,'scope':report['scope']})
    return dest


def serve(port=4010):
    dest=ROOT/'outputs/review'
    if not (dest/'data.json').exists():
        raise RuntimeError('Run build-review first')
    handler=functools.partial(MediaHandler,directory=str(dest))
    server=http.server.ThreadingHTTPServer(('127.0.0.1',port),handler)
    print(f'Review page: http://127.0.0.1:{port} — Ctrl-C stops the local server.',flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
