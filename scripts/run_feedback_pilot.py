"""Feedback prototype setup; real timing requires a later fresh activation."""
import argparse
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'vendor/moment_detr')]


def save(path,value):
    with Path(path).open('x') as out:json.dump(value,out,indent=2,allow_nan=False);out.write('\n')


def tiny_base():
    from moment_detr.model import MomentDETR
    from moment_detr.transformer import Transformer
    from moment_detr.position_encoding import PositionEmbeddingSine,TrainablePositionalEncoding
    return MomentDETR(Transformer(d_model=16,nhead=2,num_encoder_layers=1,num_decoder_layers=2,dim_feedforward=32,dropout=0.,return_intermediate_dec=True),PositionEmbeddingSine(16,normalize=True),TrainablePositionalEncoding(77,16,dropout=0.),txt_dim=4,vid_dim=6,num_queries=3,input_dropout=0.,aux_loss=False,span_loss_type='l1',use_txt_pos=False,n_input_proj=2)


def fixture(args):
    args.output.mkdir(parents=True,exist_ok=False)
    def audit(event,values):
        if event=='open' and isinstance(values[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(values[0])).resolve()
            if any(path.is_relative_to(ROOT/name) for name in ['.cache','data','outputs','reports']):raise PermissionError('Synthetic fixture cannot open benchmark/model/study artifacts')
    sys.addaudithook(audit)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    import torch
    from clarify_video.feedback_model import FeedbackLocalizer,criterion,objective,target_spans,crop_inputs,frozen_crop_control
    torch.set_num_threads(2);torch.manual_seed(529)
    model=FeedbackLocalizer(tiny_base());loss_module=criterion()
    inputs=dict(src_vid=torch.randn(1,6,6),src_vid_mask=torch.ones(1,6),src_txt=torch.randn(1,3,4),src_txt_mask=torch.ones(1,3))
    window=[4.,8.]
    def prediction(output):return {key:output[key].detach().tolist() for key in ['pred_logits','pred_spans']}
    original=prediction(model(**inputs));initial=prediction(model(**inputs,shown_window=window,response='earlier'))
    original_state={name:value.clone() for name,value in model.base.state_dict().items()}
    trainable=[name for name,p in model.named_parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.01,weight_decay=.0001)
    targets={'earlier':target_spans([[0.,3.]],6),'later':target_spans([[9.,12.]],6)}
    def evaluate_loss():
        return sum(float(objective(loss_module,model(**inputs,shown_window=window,response=response),targets[response]).detach()) for response in targets)/2
    initial_loss=evaluate_loss();adapter_grad=head_grad=0.
    for _ in range(40):
        optimizer.zero_grad(set_to_none=True)
        loss=sum(objective(loss_module,model(**inputs,shown_window=window,response=response),targets[response]) for response in targets)/2
        loss.backward()
        adapter_grad=max(adapter_grad,sum(float(p.grad.norm()) for p in model.adapter.parameters() if p.grad is not None))
        head_grad=max(head_grad,sum(float(p.grad.norm()) for p in model.span_head.parameters() if p.grad is not None))
        torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.)
        optimizer.step()
    model.train()
    earlier=prediction(model(**inputs,shown_window=window,response='earlier'));later=prediction(model(**inputs,shown_window=window,response='later'))
    video=model.base.input_vid_proj(inputs['src_vid']);text=model.base.input_txt_proj(inputs['src_txt'])
    difference=float((model.residual(video,text,inputs['src_vid_mask'],inputs['src_txt_mask'],window,'earlier')-model.residual(video,text,inputs['src_vid_mask'],inputs['src_txt_mask'],window,'later')).norm().detach())
    changed=[name for name,value in model.base.state_dict().items() if not torch.equal(value,original_state[name])]
    rejected=False
    try:model(**inputs,shown_window=window,response='earlier',references=[[0.,3.]])
    except TypeError:rejected=True
    invalid=False
    try:model(**inputs,shown_window=window,response='oracle-correct')
    except ValueError:invalid=True
    torch.save(model.state_dict(),args.output/'synthetic-state.pt')
    reloaded=FeedbackLocalizer(tiny_base());reloaded.load_state_dict(torch.load(args.output/'synthetic-state.pt',map_location='cpu',weights_only=True))
    cropped=crop_inputs(inputs,dict(first=1,stop=3))
    candidate=frozen_crop_control(model.base,inputs,[dict(start=4.,end=8.,score=.9,rank=1),dict(start=0.,end=3.,score=.8,rank=2)],window,'earlier',12.)
    save(args.output/'result.json',dict(mode='tiny_random_synthetic',pretrained_checkpoint_loaded=False,original_prediction=original,initial_feedback_prediction=initial,final_query_only_prediction=prediction(model(**inputs)),final_unsure_prediction=prediction(model(**inputs,shown_window=window,response='unsure')),final_earlier_prediction=earlier,final_later_prediction=later,initial_loss=initial_loss,final_loss=evaluate_loss(),adapter_gradient_norm=adapter_grad,head_gradient_norm=head_grad,feedback_residual_difference_norm=difference,original_changed_parameters=changed,trainable_prefixes=sorted({name.split('.')[0] for name in trainable}),reload_prediction=prediction(reloaded(**inputs,shown_window=window,response='earlier')),extra_annotation_input_rejected=rejected,bad_response_rejected=invalid,original_training_mode=model.base.training,cropped_tef=cropped['src_vid'][0,:,-2:].tolist(),crop_query_unchanged=torch.equal(cropped['src_txt'],inputs['src_txt']),crop_control_candidate_valid=0<=candidate['start']<candidate['end']<=4.))


def timing_fixture(args):
    args.output.mkdir(parents=True,exist_ok=False)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2')
    import torch
    from clarify_video.feedback_timing import measure
    torch.set_num_threads(2);torch.manual_seed(530)
    inputs=dict(src_vid=torch.randn(1,6,6),src_vid_mask=torch.ones(1,6),src_txt=torch.randn(1,3,4),src_txt_mask=torch.ones(1,3))
    rows=[dict(source_video_id=f'synthetic-{i}',duration=12.,candidates=[dict(start=4.,end=8.,score=.9,rank=1)]) for i in range(8)]
    measure(rows,tiny_base,lambda row:inputs,args.output,lambda:None,synthetic=True)


def worker(output,stop_at):
    import signal,time
    from datetime import datetime
    from clarify_video.reranker_data import sha
    config=json.loads((output/'config.json').read_text());prepared=Path(config['prepared'])
    if sha(prepared/'manifest.json')!=config['manifest_sha256'] or sha(prepared/'activation-consumed.json')!=config['activation_sha256']:raise ValueError('Feedback authorization binding changed')
    manifest=json.loads((prepared/'manifest.json').read_text());request=json.loads((prepared/'activation-consumed.json').read_text())
    if request['authorized'] is not True or request['scope']!='video-feedback-timing-only':raise ValueError('Feedback timing activation required')
    for _ in range(20):
        if (output/'launch.json').exists():break
        time.sleep(.05)
    launch=json.loads((output/'launch.json').read_text())
    if launch['worker_pid']!=os.getpid() or launch['supervisor_pid']!=os.getppid():raise ValueError('Timing worker is not owned by the supervisor')
    for path,expected in {**manifest['source_sha256'],**manifest['input_sha256']}.items():
        if sha(path)!=expected:raise ValueError('Frozen feedback source/input changed')
    allowed={Path(r['cache_path']).resolve() for r in manifest['rows']}|{Path(manifest['baseline_checkpoint']).resolve()}
    def audit(event,values):
        if event in ('socket.connect','socket.bind'):raise PermissionError('No network in feedback timing')
        if event=='open' and isinstance(values[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(values[0])).resolve()
            if path.is_relative_to(ROOT/'.cache') and path not in allowed:raise PermissionError('Cache outside fixed eight sources')
            if path.is_relative_to(ROOT/'data') or path.is_relative_to(ROOT/'reports'):raise PermissionError('No real targets, finals or participant data in pilot')
            if path.is_relative_to(ROOT/'outputs') and not path.is_relative_to(prepared):raise PermissionError('Historical outputs are closed')
            checkpoint_root=ROOT/'vendor/moment_detr/run_on_video/moment_detr_ckpt'
            if path.is_relative_to(checkpoint_root) and path not in allowed:raise PermissionError('Checkpoint outside frozen baseline')
    sys.addaudithook(audit)
    os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',CUDA_VISIBLE_DEVICES='-1')
    stopped=False
    def stop(*unused):
        nonlocal stopped
        stopped=True
    for signum in [signal.SIGTERM,signal.SIGINT]:signal.signal(signum,stop)
    deadline=datetime.fromisoformat(request['hard_stop_at']).timestamp()-30
    def check_stop():
        if stopped or time.time()>=min(stop_at,deadline):raise InterruptedError('signal_or_user_window')
    from clarify_video.feedback_timing import measure,save as atomic_save
    def load_base():
        import torch
        import importlib.metadata as metadata
        torch.set_num_threads(2);torch.set_num_interop_threads(2)
        checkpoint=Path(manifest['baseline_checkpoint'])
        if sha(checkpoint)!=manifest['baseline_checkpoint_expected_sha256']:raise ValueError('Baseline checkpoint hash mismatch')
        with torch.serialization.safe_globals([argparse.Namespace]):payload=torch.load(checkpoint,map_location='cpu',weights_only=True)
        from moment_detr.model import build_model
        options=payload['opt'];options.device='cpu';base,_=build_model(options);base.load_state_dict(payload['model'])
        if base.num_queries!=10 or base.input_vid_proj[0].LayerNorm.normalized_shape!=(514,) or base.input_txt_proj[0].LayerNorm.normalized_shape!=(512,):raise ValueError('Unexpected production localizer architecture')
        atomic_save(output/'runtime.json',dict(torch=metadata.version('torch'),numpy=metadata.version('numpy'),cpu_threads=2))
        return base
    def load_inputs(row):
        import numpy as np
        import torch
        path=Path(row['cache_path'])
        if sha(path)!=row['cache_sha256']:raise ValueError('Fixed feature cache changed')
        with np.load(path,allow_pickle=False) as cache:video,text=cache['video'].copy(),cache['text'].copy()
        if video.ndim!=2 or text.ndim!=2 or video.shape[1]!=512 or text.shape[1]!=512 or not 0<len(video)<=75 or not 0<len(text)<=77 or not np.isfinite(video).all() or not np.isfinite(text).all():raise ValueError('Invalid cached features')
        vf=torch.from_numpy(video).float();tf=torch.from_numpy(text).float();starts=torch.arange(len(vf))/len(vf)
        return dict(src_vid=torch.cat([vf,torch.stack([starts,starts+1/len(vf)],dim=-1)],dim=-1).unsqueeze(0),src_vid_mask=torch.ones(1,len(vf)),src_txt=tf.unsqueeze(0),src_txt_mask=torch.ones(1,len(tf)))
    try:measure(manifest['rows'],load_base,load_inputs,output,check_stop)
    except InterruptedError as error:atomic_save(output/'result.json',dict(status='partial',reason=str(error),automatic_resume=False,scientific_training_authorized=False))
    except Exception as error:
        atomic_save(output/'result.json',dict(status='failed',reason=str(error),error_type=type(error).__name__,automatic_retry=False,scientific_training_authorized=False));raise


def main():
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        parser=argparse.ArgumentParser();parser.add_argument('--worker',action='store_true');parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stop-at',type=float,required=True)
        args=parser.parse_args();worker(args.output,args.stop_at);return
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    qa=sub.add_parser('fixture');qa.add_argument('--output',type=Path,required=True)
    real=sub.add_parser('run');real.add_argument('--prepared',type=Path,required=True);real.add_argument('--activation',type=Path)
    timed=sub.add_parser('timing-fixture');timed.add_argument('--output',type=Path,required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--output',type=Path,required=True);prep.add_argument('--original-manifest',type=Path,required=True)
    check=sub.add_parser('check-activation');check.add_argument('--prepared',type=Path,required=True);check.add_argument('--activation',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='fixture':fixture(args)
    elif args.command=='timing-fixture':timing_fixture(args)
    elif args.command=='prepare':
        from clarify_video.feedback_pilot_control import prepare
        if args.output.exists():raise ValueError('Prepared feedback evidence already exists')
        manifest=prepare(ROOT,args.original_manifest)
        args.output.mkdir(parents=True,exist_ok=False);save(args.output/'manifest.json',manifest)
        save(args.output/'activation-template.json',dict(authorized=False,scope='video-feedback-timing-only',manifest_sha256=None,authorized_at=None,expires_at=None,hard_stop_at=None,seconds_cap=1800,cpu_threads=2,sampled_memory_bytes=3000000000,ledger=str(args.output.resolve()/'ledger'),user_instruction='Fill only after fresh user availability for this pilot.'))
    else:
        from clarify_video.feedback_pilot_control import validate
        validate(ROOT,args.prepared,args.activation)
        if args.command=='check-activation':print('Feedback activation verified; no worker started')
        else:
            command=[str(ROOT.parent/'time-series-benchmark/.venv/bin/python'),'-B',str(ROOT/'scripts/supervise_feedback_pilot.py'),'--prepared',str(args.prepared),'--activation',str(args.activation)]
            os.execv(command[0],command)

if __name__=='__main__':main()
