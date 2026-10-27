"""Real tiny-model CLI study, source isolation and matched-control receipts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]


def run():
    env=dict(os.environ,OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',VECLIB_MAXIMUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1')
    with tempfile.TemporaryDirectory(prefix='feedback-study-synthetic-') as tmp:
        tmp=Path(tmp);output=tmp/'normal'
        command=[sys.executable,'-B',str(ROOT/'scripts/run_feedback_study.py'),'fixture','--output',str(output)]
        done=subprocess.run(command,env=env,capture_output=True,text=True)
        assert done.returncode==0,done.stderr
        result=json.loads((output/'result.json').read_text())
        assert result['status']=='complete' and result['mode']=='tiny_synthetic_only'
        assert set(result['train_sources']).isdisjoint(result['dev_sources'])
        assert result['pretrained_checkpoint_loaded'] is False
        assert result['original_state_unchanged'] and result['all_reload_exact']
        assert result['matched_trainable_parameters'] and result['all_adapter_gradients_nonzero']
        assert result['all_training_parameters_changed']
        assert result['paired_initialization_exact'] and result['matched_episode_history']
        assert result['first_update_gradients_valid']
        assert result['metrics']['filter']['hits']==len(result['dev_sources']) and not result['gate_passed']
        assert len(result['corrupted_sources'])==1
        assert sum(a!=b for a,b in zip(result['clean_responses'],result['noisy_responses']))==1
        for fit in result['fits']:
            history=json.loads(Path(fit['history']).read_text())
            selected=max(history,key=lambda r:(r['dev_hits'],r['dev_mean_iou'],-r['epoch']))
            assert fit['selected_epoch']==selected['epoch']
            if fit['family']=='query_only':
                filtered=max(history,key=lambda r:(r['filtered_dev_hits'],r['filtered_dev_mean_iou'],-r['epoch']))
                assert fit['filtered_selected_epoch']==filtered['epoch']
        assert set(result['metrics'])=={'original','filter','crop','query_only','query_only_filter','feedback'}
        for metrics in result['metrics'].values():assert metrics['count']==len(result['dev_sources'])
        assert result['feedback_signal_isolated'] and result['unsure_original_exact']
        changed=tmp/'changed-dev'
        done=subprocess.run(command[:-1]+[str(changed),'--flip-dev'],env=env,capture_output=True,text=True)
        assert done.returncode==0,done.stderr
        second=json.loads((changed/'result.json').read_text())
        assert result['last_training_state_digests']==second['last_training_state_digests'],'Development references changed fitted parameters'
        assert subprocess.run(command,env=env,capture_output=True).returncode!=0
        absent=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_feedback_study.py'),'run','--prepared',str(tmp/'missing')],env=env,capture_output=True,text=True)
        assert absent.returncode!=0 and 'activation' in absent.stderr.lower()
        return dict(status='passed',mode='tiny_synthetic_only',checks=['actual tiny-model paired scientific CLI','source-disjoint fitting/development','changed development references leave training states identical','matched trainable parameter counts and nonzero adapter gradients','original and unsure preservation','same-feedback controls on identical cases','save/reload equality','overwrite and absent activation refusal'],command='.venv/bin/python -B tests/e2e_feedback_study.py')


if __name__=='__main__':
    result=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(result,indent=2))
