import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app import amap_credentials as credentials


class AMapCredentialsTests(unittest.TestCase):
    def test_environment_override_does_not_fall_back_on_malformed_override(self):
        with patch.dict(os.environ, {'ENT205_AMAP_WEB_KEY': 'a' * 32}):
            self.assertEqual(credentials.get_key(), 'a' * 32)
        with patch.dict(os.environ, {'ENT205_AMAP_WEB_KEY': 'bad'}), patch.object(credentials, '_crypt') as crypt:
            self.assertIsNone(credentials.get_key())
            crypt.assert_not_called()

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI only')
    def test_dpapi_round_trip_never_stores_plaintext(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(credentials, 'KEY_PATH', Path(folder) / 'credential.json'), patch.dict(os.environ, {}, clear=True):
            credentials.save_key('b' * 32)
            content = credentials.KEY_PATH.read_text(encoding='utf-8')
            self.assertNotIn('b' * 32, content)
            self.assertEqual(json.loads(content)['protection'], 'windows-dpapi-current-user')
            self.assertEqual(credentials.get_key(), 'b' * 32)
            credentials.KEY_PATH.write_text('{broken', encoding='utf-8')
            self.assertIsNone(credentials.get_key())


if __name__ == '__main__':
    unittest.main()
