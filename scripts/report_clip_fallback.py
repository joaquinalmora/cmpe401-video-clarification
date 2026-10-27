"""Reproduce CLIP candidate selection/metrics from caches, never loads a model."""
import argparse
import json
from math import comb
import os
from pathlib import Path
import sys
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from clarify_video.data import digest,write_json
from clarify_video.metrics import temporal_iou
from clarify_video.clip_fallback import project_query,replace_third


def report(output,qa=False):
    cfg=json.loads((output/'config.json').read_text())
    manifest_path=output/'manifest.json' if qa else Path(cfg['manifest']);manifest=json.loads(manifest_path.read_text());settings=manifest['config'];planned=manifest['queries']
    if not qa:assert digest(manifest_path)==cfg['manifest_sha256'] and manifest['source_sha256']==cfg['source_sha256']
    index={str(row['qid']):i for i,row in enumerate(planned)};assert len(index)==len(planned) and len({r['source_video_id'] for r in planned})==len(planned)
    destination=output/'cached-report' if qa else ROOT/'reports'/cfg['experiment_family'];destination.mkdir(exist_ok=True)
    state=json.loads((output/'collection-state.json').read_text());projection=np.load(output/'text-projection.npy');rows=[]
    for committed in state['rows']:
        ident=str(committed['qid']);path=output/'cases'/(ident+'.json');assert digest(path)==committed['case_sha256'];row=json.loads(path.read_text());plan=planned[index[ident]];assert row['source_video_id']==plan['source_video_id'] and row['references']==plan['relevant_windows'] and row['duration']==plan['duration']
        feature=output/'cases'/(ident+'.npz');assert digest(feature)==row['saved_features_sha256']
        with np.load(feature) as data:alternative=replace_third(row['choices'],row['duration'],data['video'],project_query(data['text'],projection))
        assert alternative==row['alternative'] and row['choices'][:2]==alternative[:2]
        def overlap(choices):return max((temporal_iou([c['start'],c['end']],ref) for c in choices for ref in row['references']),default=0.)
        baseline=overlap(row['choices']);new=overlap(alternative);raw=overlap(row['candidates']);first=overlap(row['choices'][:1]);assert first==overlap(alternative[:1])
        rows.append({'qid':ident,'source_video_id':row['source_video_id'],'baseline_best_iou':baseline,'fallback_best_iou':new,'raw_best_iou':raw,'first_iou_unchanged':first,'baseline_hit':baseline>=.5,'fallback_hit':new>=.5,'baseline_local_seconds':row['baseline_local_seconds'],'incremental_seconds':row['incremental_seconds'],'network_seconds':row['network_seconds'],'feature_cache_hit':row.get('feature_cache_hit',False),'third_changed':[(c['start'],c['end']) for c in row['choices'][2:]]!=[(c['start'],c['end']) for c in alternative[2:]]})
    assert len({r['qid'] for r in rows})==len(rows) and len(rows)==len(state['rows'])
    n=len(planned);done=len(rows);a=np.zeros(n);b=np.zeros(n);a7=np.zeros(n);b7=np.zeros(n)
    for row in rows:
        i=index[row['qid']];a[i]=row['baseline_hit'];b[i]=row['fallback_hit'];a7[i]=row['baseline_best_iou']>=.7;b7[i]=row['fallback_best_iou']>=.7
    delta=b-a;gains=int(np.sum(delta>0));losses=int(np.sum(delta<0));rng=np.random.default_rng(settings['bootstrap_seed']);samples=delta[rng.integers(0,n,(settings['bootstrap_resamples'],n))].mean(1);interval=np.quantile(samples,[.025,.975]).tolist()
    base_seconds=sum(r['baseline_local_seconds'] for r in rows);extra_seconds=sum(r['incremental_seconds'] for r in rows);ratio=extra_seconds/base_seconds if base_seconds else None
    completed_ids=[index[r['qid']] for r in rows];rescuable=sum(r['fallback_hit'] and r['raw_best_iou']<.5 for r in rows)
    discordant=gains+losses;exact_p=min(1.,2*sum(comb(discordant,i) for i in range(min(gains,losses)+1))/2**discordant) if discordant else 1.
    complete=state['status']=='complete';gate=bool(complete and done/n>=settings['min_completion'] and float(delta.mean())>=settings['min_gain'] and float((b7-a7).mean())>=-settings['max_iou7_loss'] and ratio is not None and ratio<=settings['max_incremental_ratio'])
    result={'scientific_status':state['status'],'stop_reason':state['reason'],'qa_synthetic':qa,'planned':n,'completed':done,'attempted':state['attempts'],'failures':state['failures'],'unattempted_qids':state['unattempted_qids'],'baseline_hits':int(a.sum()),'fallback_hits':int(b.sum()),'gains':gains,'losses':losses,'paired_net_count':gains-losses,'exact_paired_two_sided_p':exact_p,'best_iou_improved':sum(r['fallback_best_iou']>r['baseline_best_iou'] for r in rows),'best_iou_worsened':sum(r['fallback_best_iou']<r['baseline_best_iou'] for r in rows),'third_candidate_changed':sum(r['third_changed'] for r in rows),'net_coverage_change_all_planned':float(delta.mean()),'paired_source_bootstrap95':interval,'bootstrap_seed':settings['bootstrap_seed'],'bootstrap_resamples':settings['bootstrap_resamples'],'baseline_coverage_completed':float(a[completed_ids].mean()) if done else None,'fallback_coverage_completed':float(b[completed_ids].mean()) if done else None,'net_change_completed':float(delta[completed_ids].mean()) if done else None,'iou7_net_change_all_planned':float((b7-a7).mean()),'mean_best_iou_baseline_completed':float(np.mean([r['baseline_best_iou'] for r in rows])) if done else None,'mean_best_iou_fallback_completed':float(np.mean([r['fallback_best_iou'] for r in rows])) if done else None,'raw_proposal_miss_rescues':rescuable,'baseline_local_seconds_sum':base_seconds,'incremental_seconds_sum':extra_seconds,'added_compute_ratio':ratio,'network_seconds_sum':sum(r['network_seconds'] for r in rows),'feature_cache_hits':sum(r['feature_cache_hit'] for r in rows),'mean_incremental_ms':1000*extra_seconds/done if done else None,'network_payload_bytes':state['network_bytes'],'advancement_gate_passed':gate,'rows':rows,'all_AB_and_direct_identical':True,'scope':'Candidate availability on project-prospective officialTRAIN sources, possibly seen by upstream model; no human answerability or benefit.'}
    control_path=output/'control.json'
    if control_path.exists():
        c=json.loads(control_path.read_text());assert c['config_sha256']==digest(output/'config.json');result['supervised_wall_seconds']=c['wall_seconds'];result['peak_tree_rss_bytes']=c['peak_tree_rss_bytes'];result['supervisor_status']=c['status']
    receipt=output/'result.json'
    if receipt.exists() and not qa:
        r=json.loads(receipt.read_text());assert r['projection_sha256']==digest(output/'text-projection.npy');result['model_initialization_seconds']=r['model_initialization_seconds'];result['timing_gate']=r['timing_gate']
    write_json(destination/'results.json',result);write_json(destination/'verification.json',{'passed':True,'no_model_execution':True,'manifest_sha256':digest(manifest_path),'committed_cases_features_and_choices_verified':done,'paired_counts_recomputed':True,'all_AB_and_direct_identical':True,'historical_final_outcomes_unread':True})
    plan_name='clip-candidate-fallback-replication-plan.md' if 'replication' in cfg['experiment_family'] else 'clip-candidate-fallback-plan.md'
    next_step='This is the single planned exact-method replication. Report its own gate regardless of the pilot; stop this variant after this result, with no further automatic replication or retuning.' if 'replication' in cfg['experiment_family'] else 'A passing point-estimate gate warrants considering a later independent replication.'
    text=['# CLIP-guided third candidate — October15,2026','',f"Scientific status: **{state['status']}**; completed {done}/{n}, gains {gains}, losses {losses}, net {gains-losses}. Stop reason: {state['reason'] or 'all planned cases attempted'}.",'',f"Three-choice operational coverage: {int(a.sum())}/{n} → {int(b.sum())}/{n}; net {delta.mean():+.2%}, paired source-bootstrap95% interval [{interval[0]:+.2%}, {interval[1]:+.2%}]. Shared unavailable cases contribute zero hits to each method; completed-pair metrics and failures remain explicit in results.json.",'',f"Additional local computation: {ratio:.2%}; downloads and model initialization excluded from this ratio." if ratio is not None else 'No completed pair for timing.',f"Original-ten miss rescues: {rescuable}. A/B and direct answers are identical. Prespecified advancement gate: **{gate}**.",'',f"Exact two-sided paired test: p={exact_p:.4g}; best IoU improved {result['best_iou_improved']} and worsened {result['best_iou_worsened']} cases. Third interval changed in {result['third_candidate_changed']}/{done} completed cases. A small number of discordant cases limits evidence even if a percentile bootstrap interval excludes zero.",'', next_step+' An interval crossing zero leaves direction uncertain. These sources are prospective to this workflow and may have trained the released upstream model. Coverage does not measure human answerability, harmful switching, effort or human benefit. No policy is promoted or threshold retuned.','', f'[Frozen plan](../../docs/{plan_name}) · [Cached verification](verification.json) · [All paired cases and timing](results.json).']
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    counts=[sum(r['baseline_hit'] and r['fallback_hit'] for r in rows),gains,losses,sum(not r['baseline_hit'] and not r['fallback_hit'] for r in rows),n-done]
    fig,axes=plt.subplots(1,2,figsize=(10,4))
    axes[0].bar(['Both hit','Gain','Loss','Both miss','Unavailable'],counts,color=['#48627c','#298779','#b46850','#88939c','#c8ced3']);axes[0].set_ylabel('Planned source groups');axes[0].tick_params(axis='x',rotation=20)
    if rows:
        axes[1].scatter([1000*r['baseline_local_seconds'] for r in rows],[1000*r['incremental_seconds'] for r in rows],s=12,color='#298779');axes[1].set_xlabel('Baseline local processing (ms)');axes[1].set_ylabel('Added fallback processing (ms)')
    for ax in axes:ax.grid(axis='y',alpha=.2)
    fig.suptitle(f'Paired candidate coverage, {done}/{n} completed; {state["status"]}');fig.tight_layout()
    for extension in ['png','svg']:fig.savefig(destination/('paired-results.'+extension),dpi=160)
    plt.close(fig);text+=['','![Paired changes and local computation](paired-results.png)']
    (destination/'summary.md').write_text('\n'.join(text)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}));return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--qa',action='store_true');args=p.parse_args();report(args.output.resolve(),args.qa)
