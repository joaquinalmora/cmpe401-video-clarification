"""Future timing pilot: real-cache inference and synthetic-only optimization."""
import json
from pathlib import Path
import time


def save(path,value):
    temporary=Path(path).with_suffix('.tmp');temporary.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');temporary.replace(path)


def measure(rows,load_base,load_inputs,output,check_stop,synthetic=False):
    started=time.perf_counter()
    import torch
    import torch.nn.functional as F
    from .feedback_model import FeedbackLocalizer,criterion,objective,frozen_crop_control
    from .feedback_protocol import filter_candidate
    check_stop();base=load_base();base.eval();model=FeedbackLocalizer(base)
    original={name:value.clone() for name,value in base.state_dict().items()}
    load_seconds=time.perf_counter()-started
    cases=[]
    for row in rows:
        check_stop();begin=time.perf_counter();inputs=load_inputs(row);prepare_seconds=time.perf_counter()-begin
        times={}
        with torch.no_grad():
            for response in [None,'earlier','later','overlap']:
                check_stop();begin=time.perf_counter();result=model(**inputs,shown_window=[row['candidates'][0]['start'],row['candidates'][0]['end']],response=response)
                if not all(torch.isfinite(result[key]).all() for key in ['pred_spans','pred_logits']):raise ValueError('Nonfinite inference output')
                times[str(response)]=time.perf_counter()-begin
        shown=[row['candidates'][0]['start'],row['candidates'][0]['end']]
        controls={}
        for response in ['earlier','later','overlap']:
            check_stop();begin=time.perf_counter()
            frozen_crop_control(base,inputs,row['candidates'],shown,response,row['duration'])
            filter_candidate(row['candidates'],shown,response)
            controls[response]=time.perf_counter()-begin
        cases.append(dict(source=row['source_video_id'],cache_prepare_seconds=prepare_seconds,inference_seconds=times,control_seconds=controls))
        save(output/'case-progress.json',dict(completed=len(cases),planned=len(rows)))
    save(output/'case-timings.json',cases)
    video_length,text_length=(6,3) if synthetic else (75,77)
    video_dimension=base.input_vid_proj[0].LayerNorm.normalized_shape[0]
    text_dimension=base.input_txt_proj[0].LayerNorm.normalized_shape[0]
    warmup,timed=(1,3) if synthetic else (5,100)
    repetitions=[];total_updates=0;loss_module=criterion()
    for seed in [531,532,533]:
        check_stop();torch.manual_seed(seed);model=FeedbackLocalizer(base)
        visual=F.normalize(torch.randn(1,video_length,video_dimension-2),dim=-1)
        starts=torch.arange(video_length,dtype=torch.float32)/video_length
        inputs=dict(src_vid=torch.cat([visual,torch.stack([starts,starts+1/video_length],dim=-1).unsqueeze(0)],dim=-1),src_vid_mask=torch.ones(1,video_length),src_txt=F.normalize(torch.randn(1,text_length,text_dimension),dim=-1),src_txt_mask=torch.ones(1,text_length))
        targets=[dict(spans=torch.tensor([[.1,.1],[.28,.12],[.48,.1],[.68,.12],[.88,.1]],dtype=torch.float32))]
        shown=[.35*2*video_length,.65*2*video_length]
        parameters=[p for p in model.parameters() if p.requires_grad]
        optimizer=torch.optim.AdamW(parameters,lr=1e-4,weight_decay=1e-4)
        warm_started=time.perf_counter();step_times=[];last_grad=0.
        for step in range(warmup+timed):
            check_stop();begin=time.perf_counter();optimizer.zero_grad(set_to_none=True)
            response=['earlier','later','overlap'][step%3]
            result=model(**inputs,shown_window=shown,response=response)
            loss=objective(loss_module,result,targets)
            if not torch.isfinite(loss):raise ValueError('Nonfinite synthetic loss')
            loss.backward();last_grad=float(torch.nn.utils.clip_grad_norm_(parameters,.1,error_if_nonfinite=True));optimizer.step();total_updates+=1
            if step==warmup-1:warm_seconds=time.perf_counter()-warm_started
            if step>=warmup:step_times.append(time.perf_counter()-begin)
            save(output/'step-progress.json',dict(seed=seed,updates_in_repetition=step+1,updates_completed=total_updates,synthetic_only=True))
        if any(not torch.equal(value,original[name]) for name,value in base.state_dict().items()):raise ValueError('Original model changed during synthetic training')
        repetitions.append(dict(seed=seed,warmup_steps=warmup,warmup_seconds=warm_seconds,timed_steps=timed,timed_seconds=sum(step_times),maximum_step_seconds=max(step_times),mean_step_seconds=sum(step_times)/timed,last_preclip_gradient_norm=last_grad))
    check_stop();model.eval()
    with torch.no_grad():prediction=model(**inputs,shown_window=shown,response='earlier')
    begin=time.perf_counter()
    path=output/'synthetic-benchmark-state.pt'
    torch.save(dict(purpose='synthetic timing only; never a scientific checkpoint',model=model.state_dict()),path)
    reloaded=FeedbackLocalizer(base);reloaded.load_state_dict(torch.load(path,map_location='cpu',weights_only=True)['model']);reloaded.eval()
    with torch.no_grad():loaded=reloaded(**inputs,shown_window=shown,response='earlier')
    for key in ['pred_spans','pred_logits']:torch.testing.assert_close(prediction[key],loaded[key],rtol=0,atol=0)
    if any(not torch.equal(value,original[name]) for name,value in base.state_dict().items()):raise ValueError('Original state changed on reload')
    result=dict(status='complete',mode='tiny_synthetic_fixture' if synthetic else 'timing_only',real_labeled_fits=0,quality_metrics_computed=False,scientific_training_authorized=False,real_cache_cases=0 if synthetic else len(rows),load_seconds=load_seconds,repetitions=repetitions,synthetic_updates=total_updates,reload_seconds=time.perf_counter()-begin,reload_exact=True,original_state_unchanged=True,trainable_parameters=sum(p.numel() for p in parameters),frozen_parameters=sum(p.numel() for p in base.parameters()),synthetic_shape=dict(video_length=video_length,text_length=text_length,batch_size=1,target_spans=5),full_study_runtime_estimated=False)
    save(output/'result.json',result);return result
