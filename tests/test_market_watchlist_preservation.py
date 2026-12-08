"""All six implementation inventories and finite reversible document adapters."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from canonical_import.mtgjson_factual import engine_binding
from card_intelligence import candidate_mana as tap,candidate_abilities as abilities
from card_intelligence import candidate_evidence_v2 as compatibility,candidate_snapshot_v2 as generic,candidate_snapshot_v3 as choice
import watchlist_preservation as guard


class WatchlistPreservation(unittest.TestCase):
    def test_all_six_bindings_exact_native_identities_and_bytes(self):
        d=guard.ledger()
        bindings=[engine_binding(),dict.fromkeys(tap._CODE),dict.fromkeys(abilities._CODE),
            compatibility.dependency_inventory(),generic.dependency_inventory(),choice.dependency_inventory()]
        self.assertEqual([len(x) for x in bindings],[12,8,9,350,352,354])
        self.assertEqual(engine_binding(),d['admission_binding'])
        self.assertEqual([tap._code_identity(),abilities._implementation(),compatibility.implementation_identity(),
            generic.implementation_identity(),choice.implementation_identity()],d['implementation_ids'])
        for name,digest in d['production'].items():
            import hashlib
            self.assertEqual(hashlib.sha256((guard.ROOT/'src'/name).read_bytes()).hexdigest(),digest,name)

    def test_exact_finite_successors_and_original_ledgers(self):
        for name,row in guard.ledger()['replacements'].items():
            from watchlist_activation_preservation import preceding_bytes
            raw=preceding_bytes(name,(guard.ROOT/name).read_bytes());self.assertEqual(guard.pin(raw),row['new'])
            self.assertEqual(guard.pin(guard.preceding_bytes(name,raw)),row['old'])
            for bad in (raw+b'future',raw[:-1],bytearray(raw),None):
                with self.assertRaises(AssertionError):guard.preceding_bytes(name,bad)
        for name,pin in guard.ledger()['historical_ledgers'].items():
            self.assertEqual(guard.pin((guard.ROOT/name).read_bytes()),pin)
        from draw_access_preservation import is_addition
        for name in guard.ADDITIONS:self.assertTrue(is_addition(guard.ROOT/name))
        with tempfile.TemporaryDirectory() as temporary:
            p=Path(temporary)/'ledger';p.write_bytes(guard.LEDGER.read_bytes()+b' ')
            with patch.object(guard,'LEDGER',p),self.assertRaises(AssertionError):guard.ledger()

    def test_inactive_templates_and_consolidated_owner_direction(self):
        root=guard.ROOT
        workflow=(root/'operations/private-market-watchlist/workflow.yml.template').read_text()
        self.assertIn('if: ${{ false }}',workflow);self.assertNotIn('\n  schedule:',workflow)
        self.assertNotIn('secrets.',workflow);self.assertIn('persist-credentials: false',workflow)
        self.assertFalse((root/'.github/workflows/private-market-watchlist.yml').exists())
        vision=(root/'VISION.md').read_text();ai=(root/'docs/AI_ARCHITECTURE_VISION.md').read_text()
        for text in ('Time to practical usefulness','comprehensiveness','composability','adaptability','autonomy','discovery'):
            self.assertIn(text,vision)
        for text in ('Category A','Category B','Category C','persistent','without code changes'):
            self.assertIn(text,ai)
        self.assertIn('partial discovery is never a full pass',(root/'docs/CODEX_WORKFLOW.md').read_text())


if __name__=='__main__':unittest.main()
