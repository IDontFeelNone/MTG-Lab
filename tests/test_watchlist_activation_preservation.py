"""Explicit successor identity and fresh native predecessor execution."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from release_evidence_preservation import implementation_identity,implementation_files,preceding_bytes
import watchlist_activation_preservation as guard


class ActivationPreservation(unittest.TestCase):
    def test_exact_successor_and_reversible_bounded_scope(self):
        d=guard.ledger();self.assertEqual(implementation_identity(),d['successor_implementation'])
        self.assertEqual(len(implementation_files()),12)
        for name,row in d['replacements'].items():
            raw=preceding_bytes(name,(guard.ROOT/name).read_bytes())
            self.assertEqual(guard.pin(raw),row['new'])
            self.assertEqual(guard.pin(guard.preceding_bytes(name,raw)),row['old'])
            # Already reconstructed views must remain composable. Only exact
            # historical pins from the independently pinned ledgers qualify.
            expected=[]
            for path in sorted(d['historical_ledgers']):
                prior=json.loads((guard.ROOT/path).read_bytes()).get('replacements',{}).get(name)
                if prior is not None:
                    for pin in (prior['old'],prior['new'],*prior.get('ancestors',[])):
                        if pin not in (row['old'],row['new']) and pin not in expected:expected.append(pin)
            self.assertEqual(row['ancestors'],sorted(expected,key=lambda pin:(pin['sha256'],pin['bytes'])))
            for bad in(raw+b'future',raw[:-1],None,bytearray(raw)):
                with self.subTest(name=name),self.assertRaises(AssertionError):guard.preceding_bytes(name,bad)
        for name,row in d['additions'].items():self.assertTrue(guard.is_addition(guard.ROOT/name))
        for name,expected in d['historical_ledgers'].items():self.assertEqual(guard.pin((guard.ROOT/name).read_bytes()),expected)
        with tempfile.TemporaryDirectory()as temporary:
            p=Path(temporary)/'ledger';p.write_bytes(guard.LEDGER.read_bytes()+b' ')
            with patch.object(guard,'LEDGER',p),self.assertRaises(AssertionError):guard.ledger()

    def test_native_predecessor_identity_and_original_interfaces_replay(self):
        self.assertEqual(guard.predecessor_runtime(),guard.ledger()['predecessor_implementation'])
        result=guard.predecessor_runtime(replay=True)
        self.assertIn('OK',result);self.assertIn('Ran 46 tests',result)

    def test_template_is_inactive_and_cannot_select_executable_release_from_inputs(self):
        text=(guard.ROOT/'operations/private-market-watchlist/workflow.yml.template').read_text()
        self.assertIn('if: ${{ false }}',text);self.assertNotIn('\n  schedule:',text)
        self.assertIn('ref: REPLACE_WITH_VALIDATED_40_CHARACTER_COMMIT',text)
        self.assertNotIn('inputs.implementation_commit',text)
        self.assertIn('id-token: write',text);self.assertIn('actions: read',text)
        self.assertIn('cancel the active run',text)
        self.assertFalse((guard.ROOT/'.github/workflows/private-market-watchlist.yml').exists())
