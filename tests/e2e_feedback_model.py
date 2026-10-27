"""Tiny random Moment-DETR integration; no pretrained models or benchmark access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]


def run():
    with tempfile.TemporaryDirectory(prefix='feedback-model-synthetic-') as tmp:
        output=Path(tmp)/'fixture'
        env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
        command=[sys.executable,'-B',str(ROOT/'scripts/run_feedback_pilot.py'),'fixture','--output',str(output)]
        done=subprocess.run(command,env=env,capture_output=True,text=True)
        assert done.returncode==0,done.stderr
        r=json.loads((output/'result.json').read_text())
        assert r['mode']=='tiny_random_synthetic' and r['pretrained_checkpoint_loaded'] is False
        assert r['initial_feedback_prediction']==r['original_prediction']
        assert r['final_unsure_prediction']==r['original_prediction']
        assert r['final_query_only_prediction']==r['original_prediction']
        assert r['final_earlier_prediction']!=r['final_later_prediction']
        assert r['final_loss']<r['initial_loss']
        assert r['adapter_gradient_norm']>0 and r['head_gradient_norm']>0
        assert r['feedback_residual_difference_norm']>0
        assert r['original_changed_parameters']==[]
        assert set(r['trainable_prefixes'])=={'adapter','span_head','class_head'}
        assert r['reload_prediction']==r['final_earlier_prediction']
        assert r['extra_annotation_input_rejected'] and r['bad_response_rejected']
        assert r['original_training_mode'] is False
        assert r['cropped_tef']==[[0.,.5],[.5,1.]]
        assert r['crop_query_unchanged']
        assert r['crop_control_candidate_valid']
        timing=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_feedback_pilot.py'),'timing-fixture','--output',str(Path(tmp)/'timing')],env=env,capture_output=True,text=True)
        assert timing.returncode==0,timing.stderr
        measured=json.loads((Path(tmp)/'timing/result.json').read_text())
        assert measured['mode']=='tiny_synthetic_fixture' and measured['synthetic_updates']==12
        assert measured['reload_exact'] and measured['original_state_unchanged']
        assert measured['quality_metrics_computed'] is False and measured['real_labeled_fits']==0
        assert subprocess.run(command,env=env,capture_output=True).returncode!=0
        missing=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_feedback_pilot.py'),'run','--prepared',str(Path(tmp)/'missing')],env=env,capture_output=True,text=True)
        assert missing.returncode!=0 and 'activation' in missing.stderr.lower()
        return dict(status='passed',mode='tiny_synthetic_only',checks=['actual vendored random Moment-DETR forward/backward through adapter','zero-init preserves original feedback predictions','original and unsure unchanged after synthetic updates','response sensitivity and nonzero adapter/head gradients','frozen original parameters and eval mode preserved','loss decreases on synthetic targets','checkpoint reload preserves prediction','annotation kwargs and invalid response rejected','overwrite and absent activation refused'],command='.venv/bin/python -B tests/e2e_feedback_model.py')

if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(result,indent=2))
