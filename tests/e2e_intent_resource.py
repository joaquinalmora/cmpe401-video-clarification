"""Synthetic process/HTTP resource pilot contract; no real models or project data."""
import json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def run():
    with tempfile.TemporaryDirectory(prefix='intent-resource-e2e-') as tmp:
        base=Path(tmp);receipts=[]
        for scenario in ['complete','failure','payload','source_timeout','hard_exit','runtime_refusal','prelaunch_stop']:
            output=base/scenario;call=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_intent_resource.py'),'fixture','--output',str(output),'--scenario',scenario],capture_output=True,text=True,timeout=35);assert call.returncode==0,call.stderr
            result=json.loads((output/'fixture-summary.json').read_text());receipts.append(result)
            assert result['allowlisted_sources']==8 and result['train_sources']==4 and result['development_sources']==4 and result['confirmation_sources']==0 and result['privileged_input_fields']==[]
            assert result['same_frozen_sample'] and result['no_model_or_quality_metrics'] and result['owned_children_ended'] and result['ledger_reconciled'] and result['charged_seconds']<=600
            if scenario=='complete':assert result['completed']==8 and result['status']=='complete' and result['all_cache_and_prediction_hashes_verified']
            elif scenario=='failure':assert result['completed']==1 and result['status']=='partial' and result['attempted']==2 and not result['automatic_retry']
            elif scenario=='prelaunch_stop':assert result['completed']==0 and result['attempted']==0 and result['status']=='partial' and result['stop_reason']=='user_stop_prelaunch'
            elif scenario=='runtime_refusal':assert result['completed']==0 and result['attempted']==0 and result['status']=='partial'
            elif scenario=='hard_exit':assert result['completed']==1 and result['attempted']==2 and result['payload_bytes']==2000 and result['status']=='partial'
            elif scenario=='payload':assert result['completed']==0 and result['status']=='partial' and result['attempted']==1 and result['payload_bytes']<=result['payload_cap']
            else:assert result['completed']==0 and result['status']=='partial' and result['attempted']==1 and result['stop_reason']=='per_source_timeout'
        return dict(status='passed',mode='synthetic_HTTP_and_owned_processes_no_models',scenarios=receipts,command='.venv/bin/python -B tests/e2e_intent_resource.py')

if __name__=='__main__':
    value=run()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x') as f:json.dump(value,f,indent=2);f.write('\n')
    print(json.dumps(value,indent=2))
