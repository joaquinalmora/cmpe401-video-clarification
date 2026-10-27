"""One categorical correction, injected after the frozen video projection."""
import copy
import torch
from torch import nn

RESPONSES=('earlier','later','overlap','unsure')


class FeedbackLocalizer(nn.Module):
    def __init__(self,base,width=64):
        super().__init__()
        if base.span_loss_type!='l1':raise ValueError('Prototype requires continuous span regression')
        self.base=base
        self.base.requires_grad_(False)
        self.span_head=copy.deepcopy(base.span_embed).requires_grad_(True)
        self.class_head=copy.deepcopy(base.class_embed).requires_grad_(True)
        dimension=base.transformer.d_model
        self.adapter=nn.Sequential(nn.Linear(2*dimension+8,width),nn.ReLU(),nn.Linear(width,dimension))
        nn.init.zeros_(self.adapter[-1].weight);nn.init.zeros_(self.adapter[-1].bias)
        self.train()

    def train(self,mode=True):
        super().train(mode)
        self.base.eval()
        return self

    def residual(self,video,text,video_mask,text_mask,shown_window,response):
        if response not in RESPONSES[:3]:raise ValueError('Adapter requires directional feedback')
        if video.shape[0]!=1 or text.shape[0]!=1:raise ValueError('Feedback prototype supports batch one')
        window=video.new_tensor(shown_window)
        if window.shape!=(2,) or not torch.isfinite(window).all() or not 0<=window[0]<window[1]:raise ValueError('Invalid displayed interval')
        n=video_mask[0].sum()
        if n<=0 or text_mask[0].sum()<=0:raise ValueError('Empty feature sequence')
        t=(torch.arange(video.shape[1],device=video.device,dtype=video.dtype)+.5)/n
        a,b=window/(2*n)
        temporal=torch.stack([t,a.expand_as(t),b.expand_as(t),t-a,t-b],dim=-1).unsqueeze(0)
        query=(text*text_mask.unsqueeze(-1)).sum(1)/text_mask.sum(1,keepdim=True)
        response_code=video.new_zeros(1,video.shape[1],3);response_code[:,:,RESPONSES.index(response)]=1
        features=torch.cat([video,query.unsqueeze(1).expand(-1,video.shape[1],-1),temporal,response_code],dim=-1)
        return self.adapter(features)*video_mask.unsqueeze(-1)

    def forward(self,src_txt,src_txt_mask,src_vid,src_vid_mask,shown_window=None,response=None):
        if response is None or response=='unsure':
            return self.base(src_txt=src_txt,src_txt_mask=src_txt_mask,src_vid=src_vid,src_vid_mask=src_vid_mask)
        if response not in RESPONSES:raise ValueError('Unsupported categorical feedback')
        video=self.base.input_vid_proj(src_vid)
        text=self.base.input_txt_proj(src_txt)
        video=video+self.residual(video,text,src_vid_mask,src_txt_mask,shown_window,response)
        source=torch.cat([video,text],dim=1)
        mask=torch.cat([src_vid_mask,src_txt_mask],dim=1).bool()
        video_position=self.base.position_embed(video,src_vid_mask)
        text_position=self.base.txt_position_embed(text) if self.base.use_txt_pos else torch.zeros_like(text)
        hidden,_=self.base.transformer(source,~mask,self.base.query_embed.weight,torch.cat([video_position,text_position],dim=1))
        return dict(pred_logits=self.class_head(hidden)[-1],pred_spans=self.span_head(hidden).sigmoid()[-1])


def criterion():
    from moment_detr.matcher import HungarianMatcher
    from moment_detr.model import SetCriterion
    return SetCriterion(matcher=HungarianMatcher(cost_span=10,cost_giou=1,cost_class=4),weight_dict={'loss_span':10.,'loss_giou':1.,'loss_label':4.},eos_coef=.1,losses=['spans','labels'],temperature=.07,span_loss_type='l1',max_v_l=75)


def objective(loss_module,outputs,targets):
    terms=loss_module(outputs,{'span_labels':targets})
    return sum(terms[key]*weight for key,weight in loss_module.weight_dict.items())


def target_spans(references,frame_count):
    """Explicit training-only conversion. All reference windows are retained."""
    windows=torch.as_tensor(references,dtype=torch.float32)
    if windows.ndim!=2 or windows.shape[1]!=2 or not len(windows) or not torch.isfinite(windows).all() or torch.any(windows[:,1]<=windows[:,0]):raise ValueError('Invalid training references')
    return [{'spans':torch.stack([(windows[:,0]+windows[:,1])/2,windows[:,1]-windows[:,0]],dim=-1)/(2*frame_count)}]


def crop_inputs(inputs,plan):
    first,stop=plan['first'],plan['stop'];length=stop-first
    visual=inputs['src_vid'][:,first:stop,:-2]
    start=torch.arange(length,device=visual.device,dtype=visual.dtype)/length
    tef=torch.stack([start,start+1/length],dim=-1).unsqueeze(0)
    return dict(src_vid=torch.cat([visual,tef],dim=-1),src_vid_mask=visual.new_ones(1,length),src_txt=inputs['src_txt'],src_txt_mask=inputs['src_txt_mask'])


@torch.no_grad()
def frozen_crop_control(base,inputs,candidates,shown,response,duration):
    from .feedback_protocol import crop_plan,map_crop_candidates,pool_candidate
    plan=crop_plan(shown,response,duration,int(inputs['src_vid_mask'][0].sum()))
    if plan is None:return dict(candidates[0])
    base.eval();outputs=base(**crop_inputs(inputs,plan))
    spans=outputs['pred_spans'][0];scores=outputs['pred_logits'][0].softmax(-1)[:,0]
    raw=torch.cat([spans,scores.unsqueeze(-1)],dim=-1).tolist()
    return pool_candidate(candidates,map_crop_candidates(raw,plan,shown,response),shown,response)
