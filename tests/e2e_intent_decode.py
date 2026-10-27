"""Generated local clip: capped decoder must preserve upstream frame values."""
import hashlib,json,subprocess,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'vendor/moment_detr')]

def run():
    began=time.monotonic()
    from run_intent_resource import read_video_limited
    import torch
    torch.set_num_threads(2);torch.set_num_interop_threads(2)
    from run_on_video.data_utils import VideoLoader
    with tempfile.TemporaryDirectory(prefix='intent-decode-e2e-') as directory:
        video=Path(directory)/'generated.mp4';subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc=size=320x240:rate=10:duration=6','-threads','1','-pix_fmt','yuv420p',str(video)],check=True,capture_output=True)
        loader=VideoLoader(framerate=.5,size=224,centercrop=True);original=loader.read_video_from_file(str(video));limited=read_video_limited(loader,str(video));assert original.shape==limited.shape==(3,3,224,224);assert torch.equal(original,limited)
        return dict(status='passed',mode='generated_clip_decode_only_no_weights_or_network',same_upstream_frame_values=True,shape=list(limited.shape),tensor_sha256=hashlib.sha256(limited.numpy().tobytes()).hexdigest(),wall_seconds=time.monotonic()-began,command='.venv/bin/python -B tests/e2e_intent_decode.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))
