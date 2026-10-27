"""Recovery checks for the standalone collection ledger."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from clarify_video.durable_collection import collect


CFG = dict(network_payload_cap=100, active_seconds_cap=30,
           min_free_disk_bytes=0, per_clip_cap=10)
ROWS = [{'qid': i} for i in range(3)]


class DurableCollectionTests(unittest.TestCase):
    def test_keyboard_interrupt_keeps_recovery_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, result = Path(tmp)/'state.json', Path(tmp)/'result.json'
            def interrupted(row, ledger, persist):
                raise KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                collect(ROWS, {'run': 'interrupt'}, state, result, CFG, interrupted)
            raw = json.loads(state.read_text())
            self.assertEqual(raw['in_flight'], 0)
            out = collect(ROWS, {'run': 'interrupt'}, state, result, CFG,
                          lambda *args: self.fail('retried'))
            self.assertEqual(out['stop_reason'], 'interrupted_case')

    def test_outcome_and_marker_are_never_saved_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, result = Path(tmp)/'state.json', Path(tmp)/'result.json'
            snapshots = []
            from unittest.mock import patch
            from clarify_video import durable_collection
            original = durable_collection._write
            def recording(path, value):
                original(path, value)
                if Path(path) == state:
                    snapshots.append(json.loads(state.read_text()))
            with patch.object(durable_collection, '_write', recording):
                collect(ROWS[:1], {'run': 'snapshot'}, state, result, CFG,
                        lambda row, ledger, persist: dict(row, done=True))
            self.assertTrue(snapshots)
            self.assertTrue(all(not (s['in_flight'] is not None and
                         s['in_flight'] in [r['qid'] for r in s['rows'] + s['failures']])
                         for s in snapshots))

    def test_terminal_caps_write_unattempted(self):
        for field, amount in [('network_bytes', 100), ('active_seconds', 30)]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                state, result = Path(tmp)/'state.json', Path(tmp)/'result.json'
                def process(row, ledger, persist):
                    ledger[field] = amount
                    persist()
                    return row
                out = collect(ROWS, {'run': field}, state, result, CFG, process)
                self.assertEqual(out['status'], 'collection_stopped')
                self.assertEqual([r['qid'] for r in out['unattempted']], [1, 2])
                self.assertTrue(result.exists())
                self.assertEqual(collect(ROWS, {'run': field}, state, result, CFG,
                                         lambda *args: self.fail('retried')), out)

    def test_pause_resume_and_terminal_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, result = Path(tmp)/'state.json', Path(tmp)/'result.json'
            calls = []
            def process(row, ledger, persist):
                calls.append(row['qid'])
                ledger['network_bytes'] += 5
                persist()
                return dict(row, done=True)
            first = collect(ROWS, {'run': 'test'}, state, result, CFG, process, max_cases=1)
            self.assertEqual((first['status'], len(first['unattempted'])), ('paused', 2))
            final = collect(ROWS, {'run': 'test'}, state, result, CFG, process)
            self.assertEqual((final['status'], calls, final['budget']['network_bytes']), ('collection_complete', [0,1,2], 15))
            self.assertEqual(collect(ROWS, {'run': 'test'}, state, result, CFG, process), final)
            with self.assertRaises(ValueError):
                collect(ROWS, {'run': 'changed'}, state, result, CFG, process)

    def test_killed_case_is_never_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, result = Path(tmp)/'state.json', Path(tmp)/'result.json'
            code = '''import json, os, sys
from pathlib import Path
from clarify_video.durable_collection import collect
cfg=json.loads(sys.argv[3]); rows=[{'qid':i} for i in range(3)]
def process(row, ledger, persist):
 ledger['network_bytes']+=5; persist(); os._exit(17)
collect(rows, {'run':'kill'}, Path(sys.argv[1]), Path(sys.argv[2]), cfg, process)
'''
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
            run = subprocess.run([sys.executable, '-c', code, str(state), str(result), json.dumps(CFG)],
                                 check=False, env=env)
            self.assertEqual(run.returncode, 17)
            def forbidden(*args):
                self.fail('interrupted case was retried')
            out = collect(ROWS, {'run': 'kill'}, state, result, CFG, forbidden)
            self.assertEqual(out['failures'][0]['qid'], 0)
            self.assertEqual(out['failures'][0]['error'], 'failed_interrupted')
            self.assertEqual(out['budget']['active_seconds'], CFG['active_seconds_cap'])
            self.assertEqual([r['qid'] for r in out['unattempted']], [1,2])
            self.assertTrue(result.exists())
