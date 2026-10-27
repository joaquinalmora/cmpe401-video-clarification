import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from clarify_video.data import digest, download


class DownloadTests(unittest.TestCase):
    def test_cached_checkpoint_requires_matching_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'weights.pt'
            path.write_bytes(b'changed checkpoint')
            with self.assertRaisesRegex(ValueError,'Checksum'):
                download('https://unused.invalid',path,100,expected_sha='0'*64)

    def test_stream_cannot_exceed_cap_even_without_length_header(self):
        response=Mock()
        response.headers={}
        response.iter_content.return_value=[b'1234',b'5678']
        response.__enter__=Mock(return_value=response)
        response.__exit__=Mock(return_value=False)
        with tempfile.TemporaryDirectory() as folder, patch('clarify_video.data.requests.get',return_value=response):
            path=Path(folder)/'clip.mp4'
            with self.assertRaisesRegex(ValueError,'size limit'):
                download('https://unused.invalid',path,6)
            self.assertFalse(path.exists())
            self.assertFalse(path.with_suffix('.mp4.partial').exists())

    def test_verified_cache_needs_no_network(self):
        with tempfile.TemporaryDirectory() as folder, patch('clarify_video.data.requests.get') as get:
            path=Path(folder)/'weights.pt'
            path.write_bytes(b'weights')
            self.assertEqual(download('https://unused.invalid',path,100,digest(path)),7)
            get.assert_not_called()


if __name__=='__main__':
    unittest.main()
