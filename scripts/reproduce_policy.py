"""Recreate the small ignored model from committed v1 evidence, without retuning.

Requires the project's pinned Python environment. No media or network is needed.
The candidate artifact must match the original model hash before installation.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from clarify_video.data import ROOT, digest, write_json
from clarify_video.policy import FEATURES, fit_logistic, policy_features, predict_probability


def main():
    folder=ROOT/'reports/policy-oracle-v1';out=ROOT/'outputs/policy-oracle-v1'
    manifest=json.loads((folder/'manifest.json').read_text())
    data=json.loads((folder/'dataset.json').read_text())
    results=json.loads((folder/'results.json').read_text());cfg=manifest['config']
    if data['manifest_sha256']!=digest(folder/'manifest.json') or results['dataset_sha256']!=digest(folder/'dataset.json'):
        raise ValueError('Saved input hashes differ')
    if cfg['features']!=FEATURES:
        raise ValueError('Feature schema changed')
    rows=[row for row in data['rows'] if row['split']=='train']
    x=np.array([policy_features(row['choices'],row['duration']) for row in rows])
    model=fit_logistic(x,[row['oracle']['label'] for row in rows],cfg['fit_steps'],cfg['l2'])
    model.update(feature_names=FEATURES,threshold=results['selected_threshold'],
                 manifest_sha256=digest(folder/'manifest.json'),dataset_sha256=digest(folder/'dataset.json'),
                 localizer_checkpoint_sha256=data['checkpoint_sha256'],
                 scope='Oracle opportunity ask/skip model; not demonstrated human question usefulness')
    for split in ['train','dev']:
        rows=[row for row in data['rows'] if row['split']==split]
        probability=predict_probability(model,[policy_features(row['choices'],row['duration']) for row in rows])
        expected={row['qid']:row['probability'] for row in results['predictions'][split]}
        if not np.allclose(probability,[expected[row['qid']] for row in rows],rtol=0,atol=1e-12):
            raise ValueError('Reproduced probabilities differ from saved run')
    out.mkdir(parents=True,exist_ok=True)
    candidate=out/'policy.reproduced.json';write_json(candidate,model)
    if digest(candidate)!=results['model_sha256']:
        raise ValueError('Probabilities match but serialized model differs; candidate retained, original not replaced. Check pinned runtime/platform.')
    candidate.replace(out/'policy.json')
    print(json.dumps({'status':'exact_reproduction','model_sha256':results['model_sha256'],
                      'retuned':False,'original_results_modified':False},indent=2))


if __name__=='__main__':
    main()
