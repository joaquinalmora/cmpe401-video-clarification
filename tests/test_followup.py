"""Offline workflow regressions: no network or model downloads."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from clarify_video import followup
from clarify_video.data import digest, write_json
from clarify_video.policy import FEATURES


class FollowupWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.patch = patch.object(followup, 'ROOT', self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.fake = patch.object(followup, 'implementation_hashes', return_value={'fixture': 'fixed'})
        self.fake.start()
        self.addCleanup(self.fake.stop)
        annotation = self.root / 'vendor/moment_detr/data'
        annotation.mkdir(parents=True)
        rows = [{'qid': i, 'vid': f'source{i}_0_150', 'query': 'event', 'duration': 150,
                 'relevant_windows': [[20, 30]] if i % 2 else [[0, 10]]} for i in range(100)]
        (annotation / 'highlight_train_release.jsonl').write_text('\n'.join(map(json.dumps, rows)))
        (annotation / 'highlight_val_release.jsonl').write_text(json.dumps(rows[0]))
        write_json(self.root / 'reports/policy-oracle-v1/manifest.json',
                   {'train': [dict(rows[1], source_video_id='source1')], 'dev': [], 'excluded_prior_sources': ['source2'],
                    'config': {'threshold_grid': [0, .5, 1.01], 'gap_grid': [0, .08, 1.01]}})
        model = {'weights': [0.] * 8, 'bias': 0., 'mean': [0.] * 8, 'scale': [1.] * 8,
                 'threshold': 1.01, 'feature_names': FEATURES, 'localizer_checkpoint_sha256': 'frozen'}
        write_json(self.root / 'outputs/policy-oracle-v1/policy.json', model)
        write_json(self.root / 'reports/policy-oracle-v1/results.json',
                   {'model_sha256': digest(self.root / 'outputs/policy-oracle-v1/policy.json')})
        write_json(self.root / 'reports/policy-oracle-v1/audit.json', {'status': 'reviewed_for_oracle_pipeline'})
        write_json(self.root / 'provenance/video_mirror.json',
                   {'siblings': [{'rfilename': r['vid'] + '.mp4'} for r in rows]})
        (self.root / 'docs').mkdir()
        (self.root / 'docs/followup-evaluation-plan.md').write_text('fixed protocol')
        self.config = dict(followup.CONFIG, dev_count=20, evaluation_count=10, min_class_count=1,
                           bootstrap_resamples=40)

    def prepare(self):
        return followup.prepare(self.config)

    def download(self, url, destination, clip_limit, network_limit, ledger, persist):
        Path(destination).parent.mkdir(parents=True, exist_ok=True)
        Path(destination).write_bytes(b'video')
        ledger['network_bytes'] += 5
        persist()
        return 5

    class Localizer:
        checkpoint_sha = 'frozen'
        def predict(self, video, query, duration):
            return {'query': query, 'duration': duration, 'video_sha256': digest(video),
                    'checkpoint_sha256': 'frozen', 'candidates': [
                        {'start': 0., 'end': 10., 'score': .8},
                        {'start': 20., 'end': 30., 'score': .7}]}

    def collect(self, stage, **kwargs):
        return followup.collect(stage, localizer_factory=self.Localizer, downloader=self.download, **kwargs)

    def test_workflow_freezes_before_evaluation_and_reproduces(self):
        manifest = self.prepare()
        sources = [r['source_video_id'] for s in ['dev', 'evaluation'] for r in manifest[s]]
        self.assertEqual(len(sources), len(set(sources)))
        self.assertFalse(set(sources) & {'source0', 'source1', 'source2'})
        with self.assertRaises(ValueError): self.collect('evaluation')
        self.collect('dev')
        frozen = followup.freeze()
        self.assertEqual(frozen['model']['weights'], [0.] * 8)
        with self.assertRaises(ValueError): followup.freeze()
        self.collect('evaluation')
        result = followup.evaluate()
        self.assertEqual(result['evaluations']['direct']['questions'], 0)
        self.assertEqual(result['evaluations']['original_learned']['questions'], 0)
        self.assertGreater(result['evaluations']['learned']['rescues'], 0)
        before = digest(followup.folder() / 'results.json')
        self.assertTrue(followup.reproduce()['matches'])
        self.assertEqual(before, digest(followup.folder() / 'results.json'))
        self.assertEqual(result['budget']['network_bytes'], 150)
        self.assertTrue((followup.folder() / 'summary.md').exists())

    def test_resume_preserves_budget_and_never_retries_recorded_failure(self):
        self.prepare()
        calls = []
        def failing(*args):
            calls.append(args[1])
            if len(calls) == 1:
                args[4]['network_bytes'] += 3
                args[5]()
                raise OSError('fixture failure')
            return self.download(*args)
        followup.collect('dev', localizer_factory=self.Localizer, downloader=failing, max_cases=3)
        first = json.loads((followup.output() / 'budget.json').read_text())
        self.assertEqual(first['network_bytes'], 13)
        self.collect('dev')
        data = json.loads((followup.folder() / 'dev.json').read_text())
        self.assertEqual(len(data['failures']), 1)
        self.assertEqual(data['budget']['network_bytes'], 98)
        self.assertEqual(len(data['rows']), 19)

    def test_audit_rejects_changed_evidence_and_insufficient_support(self):
        self.prepare()
        self.collect('dev')
        path = followup.folder() / 'dev.json'
        original = json.loads(path.read_text())
        bad = copy.deepcopy(original)
        bad['rows'][0]['references'] = [[70, 80]]
        write_json(path, bad)
        with self.assertRaises(ValueError): followup.freeze()
        write_json(path, original)
        model_path = self.root / 'outputs/policy-oracle-v1/policy.json'
        model = json.loads(model_path.read_text()); model['bias'] = 2
        write_json(model_path, model)
        with self.assertRaises(ValueError): followup.freeze()

    def test_budget_pause_and_unsupported_development_stop_before_evaluation(self):
        self.config['network_payload_cap'] = 1
        self.prepare()
        def exhausted(url, destination, clip_limit, network_limit, ledger, persist):
            ledger['network_bytes'] = network_limit
            persist()
            raise ValueError('budget exhausted')
        followup.collect('dev', localizer_factory=self.Localizer, downloader=exhausted)
        with self.assertRaises(ValueError): followup.freeze()
        with self.assertRaises(ValueError): self.collect('evaluation')
        self.assertFalse((followup.folder() / 'evaluation.json').exists())

    def test_frozen_development_and_manifest_cannot_change(self):
        self.prepare(); self.collect('dev'); followup.freeze()
        dev = followup.folder() / 'dev.json'
        value = json.loads(dev.read_text()); value['rows'].reverse(); write_json(dev, value)
        with self.assertRaises(ValueError): self.collect('evaluation')

    def test_missing_cumulative_budget_cannot_restart_between_stages(self):
        self.prepare(); self.collect('dev'); followup.freeze()
        (followup.output() / 'budget.json').unlink()
        with self.assertRaises(ValueError): self.collect('evaluation')

    def test_support_gate_rejects_completed_but_unsupported_development(self):
        self.config['min_class_count'] = 20
        self.prepare(); self.collect('dev')
        with self.assertRaises(ValueError): followup.freeze()
        self.assertFalse((followup.folder() / 'frozen.json').exists())

    def test_frozen_threshold_tampering_is_rejected_before_evaluation(self):
        self.prepare(); self.collect('dev'); followup.freeze()
        path = followup.folder() / 'frozen.json'
        value = json.loads(path.read_text())
        value['learned_threshold'] = 1.01; value['model']['threshold'] = 1.01
        write_json(path, value)
        with self.assertRaises(ValueError): self.collect('evaluation')

    def test_freeze_archive_restores_exactly_without_committing_weights(self):
        from clarify_video.freeze_archive import archive, restore
        self.prepare(); self.collect('dev'); followup.freeze()
        before = digest(followup.folder() / 'frozen.json')
        archive(self.root)
        record = json.loads((followup.folder() / 'freeze-record.json').read_text())
        self.assertIsNone(record['record']['model'])
        self.assertNotIn('weights', json.dumps(record))
        (followup.folder() / 'frozen.json').unlink()
        (followup.output() / 'policy.json').unlink()
        restore(self.root)
        self.assertEqual(before, digest(followup.folder() / 'frozen.json'))
        followup.checked_freeze()
        original = self.root / 'outputs/policy-oracle-v1/policy.json'
        model = json.loads(original.read_text()); model['bias'] = 10; write_json(original, model)
        with self.assertRaises(ValueError): restore(self.root)
        self.assertEqual(before, digest(followup.folder() / 'frozen.json'))
