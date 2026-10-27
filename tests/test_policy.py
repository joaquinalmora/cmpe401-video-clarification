import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from clarify_video.policy import (policy_features, oracle_label, split_policy_rows,
    fit_logistic, predict_probability, simulate_policy, download_budgeted, validate_policy_dataset, apply_policy, FEATURES)


def choices(score=.8):
    return [{'start':0,'end':10,'score':score,'id':'A'}, {'start':20,'end':30,'score':.7,'id':'B'}]


class PolicyTests(unittest.TestCase):
    def test_source_disjoint_split_excludes_previous_and_all_validation(self):
        rows=[{'qid':i,'vid':f'{name}_0_150','duration':150,'query':'test'} for i,name in enumerate(['old','val','a','b','c','d'])]
        parts=split_policy_rows(rows,[rows[1]],{'old'},2,2,403)
        train={r['source_video_id'] for r in parts['train']};dev={r['source_video_id'] for r in parts['dev']}
        self.assertFalse(train & dev);self.assertEqual(train|dev,{'a','b','c','d'})
        with self.assertRaises(ValueError): split_policy_rows(rows,[rows[1]],{'old'},4,1,403)

    def test_opportunity_labels_are_not_ambiguity_labels(self):
        self.assertEqual(oracle_label(choices(),[[0,10]])['category'],'first_correct')
        self.assertEqual(oracle_label(choices(),[[20,30]])['category'],'repairable')
        self.assertEqual(oracle_label(choices(),[[50,60]])['category'],'unrepairable')
        self.assertEqual(oracle_label(choices(),[[20,30]])['label'],1)

    def test_features_use_only_candidates_and_duration(self):
        x=policy_features(choices(),150)
        self.assertEqual(len(x),8)
        self.assertTrue(np.isfinite(x).all())
        self.assertEqual(x,policy_features(choices(),150))
        with self.assertRaises(ValueError):policy_features(choices(),0)
        with self.assertRaises(ValueError):policy_features([],150)

    def test_logistic_fit_uses_training_scaler_and_reloads(self):
        x=np.array([[-2],[-1],[1],[2]],dtype=float);y=np.array([0,0,1,1])
        model=fit_logistic(x,y,steps=600)
        self.assertEqual(model['mean'],[0.0])
        p=predict_probability(model,x)
        self.assertLess(p[0],.1);self.assertGreater(p[-1],.9)
        import json
        self.assertTrue(np.allclose(p,predict_probability(json.loads(json.dumps(model)),x)))
        with self.assertRaises(ValueError):fit_logistic(x,np.ones(4))

    def test_simulator_preserves_missing_candidates_and_question_cost(self):
        rows=[{'choices':choices(),'oracle':oracle_label(choices(),[[20,30]])},
              {'choices':choices(),'oracle':oracle_label(choices(),[[50,60]])}]
        result=simulate_policy(rows,[True,True],.05)
        self.assertEqual(result['hits'],1);self.assertEqual(result['questions'],2)
        self.assertAlmostEqual(result['utility'],.45)
        self.assertEqual(simulate_policy(rows,[False,False],.05)['hits'],0)

    def test_download_budget_counts_payload_and_does_not_write_over_cap(self):
        class Response:
            headers={}
            raw=io.BytesIO(b'abcdefghij')
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def raise_for_status(self):pass
        ledger={'network_bytes':0};writes=[]
        with tempfile.TemporaryDirectory() as d,patch('clarify_video.policy.requests.get',return_value=Response()):
            p=Path(d)/'clip.mp4'
            with self.assertRaises(ValueError):download_budgeted('https://example.invalid/video',p,45,5,ledger,lambda:writes.append(ledger.copy()))
            self.assertEqual(ledger['network_bytes'],5);self.assertFalse(p.exists())
            self.assertFalse(p.with_suffix('.mp4.partial').exists());self.assertTrue(writes)

    def test_audit_rejects_reference_and_candidate_tampering(self):
        import copy
        train=dict(qid=1,vid='a_0_150',source_video_id='a',query='test',duration=150,relevant_windows=[[20,30]])
        dev=dict(train,qid=2,vid='b_0_150',source_video_id='b')
        manifest={'train':[train],'dev':[dev],'excluded_prior_sources':[]}
        rows=[]
        from clarify_video.interaction import select_choices
        for split,source in [('train',train),('dev',dev)]:
            retained=select_choices(choices())
            rows.append(dict(source,split=split,candidates=choices(),choices=retained,
                             references=source['relevant_windows'],oracle=oracle_label(retained,source['relevant_windows']),
                             features=policy_features(retained,150),checkpoint_sha256='frozen'))
        dataset={'status':'collection_complete','rows':rows,'failures':[],'checkpoint_sha256':'frozen',
                 'counts':{'train':{'repairable':1},'dev':{'repairable':1}}}
        self.assertEqual(validate_policy_dataset(manifest,dataset,{'heldout'})['completed'],2)
        for key,value in [('references',[[0,10]]),('query','changed'),('features',[0]*8),('checkpoint_sha256','changed')]:
            bad=copy.deepcopy(dataset);bad['rows'][0][key]=value
            with self.assertRaises(ValueError):validate_policy_dataset(manifest,bad,{'heldout'})
        with self.assertRaises(ValueError):validate_policy_dataset(manifest,dataset,{'a'})
        bad=copy.deepcopy(dataset);bad['rows'].append(bad['rows'][0])
        with self.assertRaises(ValueError):validate_policy_dataset(manifest,bad)

    def test_raw_timeout_is_normalized_and_conservatively_charged(self):
        import requests
        from urllib3.exceptions import ReadTimeoutError
        class Raw:
            def read(self, amount):raise ReadTimeoutError(None, None, 'stalled raw stream')
        class Response:
            headers={}
            raw=Raw()
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def raise_for_status(self):pass
        ledger={'network_bytes':0}
        with tempfile.TemporaryDirectory() as d,patch('clarify_video.policy.requests.get',return_value=Response()):
            p=Path(d)/'clip.mp4'
            with self.assertRaises(requests.RequestException):
                download_budgeted('https://example.invalid/video',p,45,5,ledger,lambda:None)
            self.assertEqual(ledger['network_bytes'],5)
            self.assertFalse(p.exists());self.assertFalse(p.with_suffix('.mp4.partial').exists())

    def test_inference_rejects_incompatible_checkpoint_and_schema(self):
        import copy
        model={'weights':[0.]*8,'bias':0.,'mean':[0.]*8,'scale':[1.]*8,
               'threshold':.4,'feature_names':FEATURES,'localizer_checkpoint_sha256':'released'}
        prediction={'candidates':choices(),'duration':150,'checkpoint_sha256':'released'}
        result=apply_policy(model,prediction)
        self.assertTrue(result['ask']);self.assertEqual(result['probability'],.5)
        self.assertEqual([c['id'] for c in result['choices']],['A','B'])
        single=dict(prediction,candidates=choices()[:1])
        self.assertFalse(apply_policy(model,single)['ask'])
        with self.assertRaises(ValueError):apply_policy(model,dict(prediction,checkpoint_sha256='adapted'))
        bad=copy.deepcopy(model);bad['feature_names']=list(reversed(FEATURES))
        with self.assertRaises(ValueError):apply_policy(bad,prediction)
