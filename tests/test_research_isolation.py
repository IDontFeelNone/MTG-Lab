import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from private_research import isolation, scope


class Isolation(unittest.TestCase):
    def test_closed_dispatch(self):
        with patch('subprocess.run', side_effect=AssertionError):
            for key in ('oracle', 'cr', 'mixed'):
                with self.assertRaises(scope.Refused):
                    isolation.isolated_index(source=key)
            with self.assertRaises(scope.Refused):
                isolation.isolated_index(processor='export')
        self.assertEqual(isolation.isolated_index(), scope.index())

    def test_processor_boundaries(self):
        marker = secrets.token_hex(24)
        with TemporaryDirectory() as root, patch.dict(os.environ, OUTSIDE_CANARY=marker):
            result = isolation.launch(root, 'proof')
            self.assertEqual(result.returncode, 0)
            self.assertFalse(result.stderr or marker.encode() in result.stdout)
            report = json.loads(result.stdout)
            self.assertEqual(set(report), {'denied', 'authored_printings', 'restarted',
                                           'cleaned', 'opens', 'writes', 'sqlite'})
            self.assertEqual((report['denied'], report['authored_printings']), (3, 2))
            self.assertTrue(report['restarted'] and report['cleaned'])
            self.assertTrue(all(0 < report[k] < 100000 for k in ('opens', 'writes', 'sqlite')))
            self.assertFalse(any(Path(root).iterdir()))
