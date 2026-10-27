"""Exploratory cached development comparison; no confirmation or human outcomes."""
import hashlib
import json
import random
from fractions import Fraction
from pathlib import Path
import torch
from .feedback_model import FeedbackLocalizer,criterion,objective,target_spans,frozen_crop_control
from .feedback_protocol import simulate_response,filter_candidate,valid_window
from .metrics import normalize_candidates,temporal_iou

PREFIX='cmpe401-feedback-cached-v1|'
DIRECTIONS=('earlier','later','overlap')


def digest_label(label):return hashlib.sha256((PREFIX+label).encode()).hexdigest()


def save(path,value):
    path=Path(path);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');tmp.replace(path)


class QueryOnly(FeedbackLocalizer):
    """Same parameters/optimization path, no displayed window or answer features."""
    def residual(self,video,text,video_mask,text_mask,shown_window,response):
        n=video_mask[0].sum();t=(torch.arange(video.shape[1],device=video.device,dtype=video.dtype)+.5)/n
        zeros=torch.zeros_like(t)
        temporal=torch.stack([t,zeros,zeros,t,t],dim=-1).unsqueeze(0)
        query=(text*text_mask.unsqueeze(-1)).sum(1)/text_mask.sum(1,keepdim=True)
        features=torch.cat([video,query.unsqueeze(1).expand(-1,video.shape[1],-1),temporal,video.new_zeros(1,video.shape[1],3)],dim=-1)
        return self.adapter(features)*video_mask.unsqueeze(-1)


def trainable_state(model):return {k:v.detach().clone() for k,v in model.state_dict().items() if not k.startswith('base.')}


def state_digest(state):
    h=hashlib.sha256()
    for key,value in sorted(state.items()):h.update(key.encode());h.update(value.cpu().contiguous().numpy().tobytes())
    return h.hexdigest()


def load_state(model,state):
    missing,unexpected=model.load_state_dict(state,strict=False)
    if unexpected or any(not key.startswith('base.') for key in missing):raise ValueError('Scientific checkpoint keys differ')


def proposals(outputs,n,duration,fallback):
    if not all(torch.isfinite(outputs[k]).all() for k in ['pred_spans','pred_logits']):raise ValueError('Nonfinite scientific prediction')
    from moment_detr.span_utils import span_cxw_to_xx
    windows=span_cxw_to_xx(outputs['pred_spans'][0])*(2*n)
    scores=outputs['pred_logits'][0].softmax(-1)[:,0]
    return normalize_candidates(torch.cat([windows,scores[:,None]],-1).tolist(),duration) or fallback


def metrics(windows,rows):
    overlaps=[max(temporal_iou(window,ref) for ref in row['references']) for window,row in zip(windows,rows)]
    return dict(count=len(rows),hits=sum(v>=.5 for v in overlaps),hit_rate=sum(v>=.5 for v in overlaps)/len(rows),mean_iou=sum(overlaps)/len(rows),ious=overlaps)


def aggregate(records):
    n=records[0]['count'];ious=[sum(r['ious'][i] for r in records)/len(records) for i in range(n)]
    hits=[sum(r['ious'][i]>=.5 for r in records)/len(records) for i in range(n)]
    total_hits=sum(r['hits'] for r in records)
    return dict(count=n,total_hits=total_hits,replicates=len(records),hits=total_hits/len(records),hit_rate=total_hits/(len(records)*n),mean_iou=sum(ious)/n,ious=ious,per_source_hits=hits)


@torch.no_grad()
def infer(model,rows,inputs,responses,stop):
    model.eval();windows=[];filtered=[]
    for row,response in zip(rows,responses):
        stop();data=inputs[row['source_video_id']];shown=[row['candidates'][0]['start'],row['candidates'][0]['end']]
        predictions=proposals(model(**data,shown_window=shown,response=response),data['src_vid'].shape[1],row['duration'],row['candidates'])
        windows.append([predictions[0]['start'],predictions[0]['end']])
        selected=filter_candidate(predictions,shown,response);filtered.append([selected['start'],selected['end']])
    return windows,filtered


def run(rows,base,inputs,output,stop,epochs=12,seeds=(541,542,543),tiny=False):
    output=Path(output);base.eval();original={k:v.clone() for k,v in base.state_dict().items()}
    train=[r for r in rows if r['split']=='train'];dev=[r for r in rows if r['split']=='dev']
    if not train or not dev or len({r['source_video_id'] for r in rows})!=len(rows):raise ValueError('Invalid source-disjoint study')
    for row in rows:
        for ref in row['references']:valid_window(ref,row['duration'])
        if not row['references']:raise ValueError('No training/development references')
    responses=[simulate_response([r['candidates'][0]['start'],r['candidates'][0]['end']],r['references'],r['duration']) for r in dev]
    eligible=[i for i,r in enumerate(responses) if r!='unsure']
    corrupted=sorted(eligible,key=lambda i:digest_label('noise|'+dev[i]['source_video_id']))[:len(eligible)//10]
    noisy=list(responses)
    for i in corrupted:
        others=[v for v in DIRECTIONS if v!=responses[i]]
        noisy[i]=others[int(digest_label('wrong|'+dev[i]['source_video_id']),16)%2]
    controls={}
    for label,answers in [('clean',responses),('noise10',noisy)]:
        windows={name:[] for name in ['original','filter','crop']}
        for row,response in zip(dev,answers):
            stop();shown=[row['candidates'][0]['start'],row['candidates'][0]['end']]
            selected={'original':row['candidates'][0],'filter':filter_candidate(row['candidates'],shown,response),'crop':frozen_crop_control(base,inputs[row['source_video_id']],row['candidates'],shown,response,row['duration'])}
            for name,c in selected.items():windows[name].append([c['start'],c['end']])
        controls[label]={name:metrics(value,dev) for name,value in windows.items()}
        save(output/('controls-'+label+'.json'),dict(responses=answers,windows=windows,metrics=controls[label]))
    loss_module=criterion();fits=[];last_digests={};parameter_counts=[];gradient_checks=[];changed_checks=[];signal_checks=[];reloads=[];updates=0;initial_digests={};episode_logs={};first_checks=[]
    for seed in seeds:
        for family,model_class in [('query_only',QueryOnly),('feedback',FeedbackLocalizer)]:
            stop();torch.manual_seed(seed);model=model_class(base);initial=trainable_state(model);initial_digests[f'{family}-{seed}']=state_digest(initial)
            parameters=[p for p in model.parameters() if p.requires_grad];parameter_counts.append(sum(p.numel() for p in parameters))
            optimizer=torch.optim.AdamW(parameters,lr=1e-4,weight_decay=1e-4)
            best=None;best_filter=None;history=[];max_adapter_grad=0.;first_checked=False;path=output/f'{family}-{seed}.pt';filter_path=output/f'{family}-filter-{seed}.pt'
            for epoch in range(epochs+1):
                stop();losses=[];episode_sources=[]
                if epoch:
                    model.train();order=list(train);random.Random(f'{PREFIX}{seed}|{epoch}').shuffle(order)
                    for row in order:
                        stop();source=row['source_video_id'];offset=int(digest_label('episode|'+source),16)%3
                        candidate=row['candidates'][[0,4,9][(epoch-1+offset)%3]];shown=[candidate['start'],candidate['end']]
                        response=simulate_response(shown,row['references'],row['duration'])
                        if response=='unsure':continue
                        data=inputs[source];optimizer.zero_grad(set_to_none=True)
                        loss=objective(loss_module,model(**data,shown_window=shown,response=response),target_spans(row['references'],data['src_vid'].shape[1]))
                        if not torch.isfinite(loss):raise ValueError('Nonfinite scientific loss')
                        loss.backward()
                        if not first_checked:
                            adapter_ok=any(p.grad is not None and torch.isfinite(p.grad).all() and bool(p.grad.abs().sum()>0) for p in model.adapter.parameters())
                            head_ok=any(p.grad is not None and torch.isfinite(p.grad).all() and bool(p.grad.abs().sum()>0) for p in list(model.span_head.parameters())+list(model.class_head.parameters()))
                            base_ok=all(p.grad is None for p in base.parameters())
                            if not (adapter_ok and head_ok and base_ok):raise ValueError('First update gradient ownership failed')
                            first_checks.append(True);first_checked=True
                        max_adapter_grad=max(max_adapter_grad,sum(float(p.grad.abs().sum()) for p in model.adapter.parameters() if p.grad is not None))
                        torch.nn.utils.clip_grad_norm_(parameters,.1,error_if_nonfinite=True);optimizer.step();updates+=1
                        losses.append(float(loss.detach()));episode_sources.append(source)
                    save(output/'training-progress.json',dict(seed=seed,family=family,epoch=epoch,updates_completed=updates))
                windows,filtered_windows=infer(model,dev,inputs,responses,stop);evaluation=metrics(windows,dev);filtered_evaluation=metrics(filtered_windows,dev)
                key=(evaluation['hits'],evaluation['mean_iou'])
                history.append(dict(epoch=epoch,training_sources=episode_sources,updates=len(losses),mean_training_loss=sum(losses)/len(losses) if losses else None,dev_hits=evaluation['hits'],dev_mean_iou=evaluation['mean_iou'],filtered_dev_hits=filtered_evaluation['hits'],filtered_dev_mean_iou=filtered_evaluation['mean_iou']))
                if best is None or key>best['key']:
                    best=dict(key=key,epoch=epoch,windows=windows)
                    torch.save(dict(purpose='exploratory reused-development model; no independent confirmation',family=family,seed=seed,epoch=epoch,state=trainable_state(model)),path)
                filter_key=(filtered_evaluation['hits'],filtered_evaluation['mean_iou'])
                if family=='query_only' and (best_filter is None or filter_key>best_filter['key']):
                    best_filter=dict(key=filter_key,epoch=epoch,windows=filtered_windows)
                    torch.save(dict(purpose='exploratory filtered-control checkpoint',state=trainable_state(model)),filter_path)
                save(output/f'{family}-{seed}-history.json',history)
            episode_logs[f'{family}-{seed}']=[r['training_sources'] for r in history]
            final_state=trainable_state(model);last_digests[f'{family}-{seed}']=state_digest(final_state)
            changed_checks.append(any(not torch.equal(v,initial[k]) for k,v in final_state.items()));gradient_checks.append(max_adapter_grad>0)
            sample=inputs[train[0]['source_video_id']];shown=[train[0]['candidates'][0]['start'],train[0]['candidates'][0]['end']]
            model.eval()
            with torch.no_grad():
                projected=model.base.input_vid_proj(sample['src_vid']);text=model.base.input_txt_proj(sample['src_txt'])
                a=model.residual(projected,text,sample['src_vid_mask'],sample['src_txt_mask'],shown,'earlier')
                b=model.residual(projected,text,sample['src_vid_mask'],sample['src_txt_mask'],[0.,2.],'later')
                signal_checks.append(torch.equal(a,b) if family=='query_only' else not torch.equal(a,b))
                baseline=base(**sample);unsure=model(**sample,shown_window=shown,response='unsure')
                for key in ['pred_spans','pred_logits']:torch.testing.assert_close(baseline[key],unsure[key],rtol=0,atol=0)
            payload=torch.load(path,map_location='cpu',weights_only=True);load_state(model,payload['state']);model.eval()
            clean_windows,filtered=infer(model,dev,inputs,responses,stop)
            assert clean_windows==best['windows'],'Checkpoint reload changed prediction';reloads.append(True)
            noise_windows,noise_filtered=infer(model,dev,inputs,noisy,stop)
            if family=='query_only':
                load_state(model,torch.load(filter_path,map_location='cpu',weights_only=True)['state']);model.eval()
                _,filtered=infer(model,dev,inputs,responses,stop)
                assert filtered==best_filter['windows'],'Filtered checkpoint reload changed prediction'
                _,noise_filtered=infer(model,dev,inputs,noisy,stop)
            record=dict(filtered_selected_epoch=best_filter['epoch'] if best_filter else None,filtered_checkpoint=str(filter_path) if best_filter else None,seed=seed,family=family,selected_epoch=best['epoch'],maximum_adapter_gradient_sum=max_adapter_grad,history=str(output/f'{family}-{seed}-history.json'),checkpoint=str(path),clean=metrics(clean_windows,dev),noise10=metrics(noise_windows,dev),clean_filter=metrics(filtered,dev),noise10_filter=metrics(noise_filtered,dev),clean_windows=clean_windows,noise_windows=noise_windows)
            fits.append(record);save(output/'fit-results.json',fits)
            if any(not torch.equal(v,original[k]) for k,v in base.state_dict().items()):raise ValueError('Frozen original changed')
    pooled={}
    for label in ['clean','noise10']:
        pooled[label]={name:aggregate([m]) for name,m in controls[label].items()}
        for family in ['query_only','feedback']:
            subset=[r for r in fits if r['family']==family];pooled[label][family]=aggregate([r[label] for r in subset])
            if family=='query_only':pooled[label]['query_only_filter']=aggregate([r[label+'_filter'] for r in subset])
    names=['original','filter','crop','query_only','query_only_filter']
    strongest=max(names,key=lambda name:(Fraction(pooled['clean'][name]['total_hits'],pooled['clean'][name]['replicates']),pooled['clean'][name]['mean_iou'],-names.index(name)))
    feedback=pooled['clean']['feedback'];control=pooled['clean'][strongest]
    paired=[]
    for seed in seeds:
        f=next(r for r in fits if r['seed']==seed and r['family']=='feedback');q=next(r for r in fits if r['seed']==seed and r['family']=='query_only')
        paired.append(dict(seed=seed,feedback_hits=f['clean']['hits'],query_only_hits=q['clean']['hits'],query_only_filter_hits=q['clean_filter']['hits'],difference=f['clean']['hits']-max(q['clean']['hits'],q['clean_filter']['hits'])))
    hit_margin=100*(feedback['total_hits']*control['replicates']-control['total_hits']*feedback['replicates'])>=3*len(dev)*feedback['replicates']*control['replicates']
    gate=hit_margin and feedback['mean_iou']>=control['mean_iou'] and all(r['difference']>=0 for r in paired)
    import numpy as np
    rng=np.random.default_rng(547);indices=rng.integers(0,len(dev),size=(10000,len(dev)))
    dh=np.asarray(feedback['per_source_hits'])-control['per_source_hits'];di=np.asarray(feedback['ious'])-control['ious']
    ci=dict(hit_rate=np.percentile(dh[indices].mean(1),[2.5,97.5]).tolist(),mean_iou=np.percentile(di[indices].mean(1),[2.5,97.5]).tolist(),conditional_on_selected_pipeline=True)
    paired_initialization=all(initial_digests[f'feedback-{seed}']==initial_digests[f'query_only-{seed}'] for seed in seeds)
    matched_episodes=all(episode_logs[f'feedback-{seed}']==episode_logs[f'query_only-{seed}'] for seed in seeds)
    result=dict(paired_initialization_exact=paired_initialization,matched_episode_history=matched_episodes,first_update_gradients_valid=len(first_checks)==2*len(seeds),status='complete',mode='tiny_synthetic_only' if tiny else 'exploratory_reused_development',pretrained_checkpoint_loaded=not tiny,train_sources=[r['source_video_id'] for r in train],dev_sources=[r['source_video_id'] for r in dev],epochs=epochs,seeds=list(seeds),updates_completed=updates,metrics=pooled['clean'],noise10_metrics=pooled['noise10'],clean_responses=responses,noisy_responses=noisy,corrupted_sources=[dev[i]['source_video_id'] for i in corrupted],fits=fits,strongest_control=strongest,gate_passed=gate,hit_rate_difference=feedback['hit_rate']-control['hit_rate'],mean_iou_difference=feedback['mean_iou']-control['mean_iou'],paired_seed_results=paired,conditional_bootstrap_95=ci,original_state_unchanged=True,all_reload_exact=all(reloads),matched_trainable_parameters=len(set(parameter_counts))==1,trainable_parameters=parameter_counts[0],all_adapter_gradients_nonzero=all(gradient_checks),all_training_parameters_changed=all(changed_checks),feedback_signal_isolated=all(signal_checks),unsure_original_exact=True,last_training_state_digests=last_digests,independent_confirmation=False,human_benefit_established=False)
    if not all([result['paired_initialization_exact'],result['matched_episode_history'],result['first_update_gradients_valid'],result['matched_trainable_parameters'],result['all_adapter_gradients_nonzero'],result['all_training_parameters_changed'],result['feedback_signal_isolated']]):raise ValueError('Scientific training path preflight failed')
    save(output/'result.json',result);return result
