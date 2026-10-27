import tempfile
import unittest
from pathlib import Path

import torch

from clarify_video.data import SOURCE_REV
from clarify_video.inference import load_adapted_state


class AdaptedCheckpointTests(unittest.TestCase):
    def test_checkpoint_from_different_feature_architecture_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'model.pt'
            torch.save({'config': {'source_revision': 'different'}, 'model': {'weight': torch.ones(1)}}, path)
            with self.assertRaisesRegex(ValueError, 'source revision'):
                load_adapted_state(path)

    def test_valid_local_checkpoint_returns_state_without_optimizer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'model.pt'
            torch.save({'config': {'source_revision': SOURCE_REV}, 'epoch': 5,
                        'model': {'weight': torch.ones(1)}, 'optimizer': {}}, path)
            state = load_adapted_state(path)
            self.assertEqual(set(state), {'weight'})
            self.assertTrue(torch.equal(state['weight'], torch.ones(1)))
