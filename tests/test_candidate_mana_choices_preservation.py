"""Pinned history, all five native inventories and actual predecessor replay."""
import ast
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from canonical_import.mtgjson_factual import engine_binding
from card_intelligence import candidate_mana as tap,candidate_abilities as abilities
from card_intelligence import candidate_evidence_v2 as evidence,candidate_snapshot_v2 as previous
from card_intelligence import candidate_snapshot_v3 as api
from card_intelligence.rules_reasoning import load_rules_reasoner,CONTEXT_ID
from card_rules_pilot.behavior_context import CONTEXT_REFERENCES
import candidate_mana_choices_preservation as guard
from watchlist_preservation import preceding_bytes as watchlist_predecessor


class ChoicePreservationTests(unittest.TestCase):
    def test_all_five_native_bindings_and_pinned_historical_evidence(self):
        d=guard.ledger()
        for name,pin in d['unchanged'].items():self.assertEqual(guard.pin(watchlist_predecessor(name,(guard.ROOT/name).read_bytes())),pin,name)
        self.assertEqual(len(engine_binding()),12);self.assertEqual(len(tap._CODE),8)
        self.assertEqual(len(abilities._CODE),9);self.assertEqual(len(evidence.dependency_inventory()),350)
        self.assertEqual(len(previous.dependency_inventory()),352)
        self.assertEqual(tap._code_identity(),d['mana_implementation_id'])
        self.assertEqual(abilities._implementation(),d['segmentation_implementation_id'])
        self.assertEqual(evidence.implementation_identity(),d['compatibility_implementation_id'])
        self.assertEqual(previous.implementation_identity(),d['generic_implementation_id'])
        self.assertEqual(engine_binding(),d['admission_binding'])

    def test_exact_replacements_reconstruct_without_historical_rebaseline(self):
        for name,row in guard.ledger()['replacements'].items():
            raw=watchlist_predecessor(name,(guard.ROOT/name).read_bytes());self.assertEqual(guard.pin(raw),row['new'])
            old=guard.preceding_bytes(name,raw);self.assertEqual(guard.pin(old),row['old'])
            self.assertEqual(guard.preceding_bytes(name,old),old)
            for bad in (raw+b'future',raw[:-1],b'X'+raw[1:],bytearray(raw),None):
                with self.subTest(name=name),self.assertRaises(AssertionError):guard.preceding_bytes(name,bad)
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'ledger';p.write_bytes(guard.LEDGER.read_bytes()+b' ')
            with patch.object(guard,'LEDGER',p),self.assertRaises(AssertionError):guard.ledger()
        altered=deepcopy(guard.ledger());name='docs/ROADMAP.md'
        altered['replacements'][name]['edit']['old']='fabricated'
        with patch.object(guard,'ledger',return_value=altered),self.assertRaises(AssertionError):
            guard.preceding_bytes(name,(guard.ROOT/name).read_bytes())

    def test_finite_additions_reject_tampering_symlinks_and_executable_files(self):
        from draw_access_preservation import is_addition
        for name in guard.ADDITIONS:
            self.assertTrue(is_addition(guard.ROOT/name))
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);p=root/name;p.parent.mkdir(parents=True);raw=(guard.ROOT/name).read_bytes();p.write_bytes(raw)
                self.assertTrue(guard.is_addition(p,root));p.write_bytes(raw+b'future')
                with self.assertRaises(AssertionError):guard.is_addition(p,root)
                p.write_bytes(raw);p.chmod(0o744)
                with self.assertRaises(AssertionError):guard.is_addition(p,root)
                p.unlink();p.symlink_to(guard.ROOT/name)
                with self.assertRaises(AssertionError):guard.is_addition(p,root)
        self.assertFalse(guard.is_addition(guard.ROOT/'src/card_intelligence/unreviewed_future.py'))

    def test_actual_354_inventory_covers_static_local_import_closure(self):
        pins=api.dependency_inventory();self.assertEqual(len(pins),354)
        self.assertEqual(set(pins)-set(previous.dependency_inventory()),set(api._NEW_FILES))
        root=guard.ROOT/'src';todo=['card_intelligence.candidate_snapshot_v3','card_intelligence.candidate_mana_families'];seen=set()
        def path(module):
            p=root.joinpath(*module.split('.'))
            return p.with_suffix('.py') if p.with_suffix('.py').is_file() else p/'__init__.py' if (p/'__init__.py').is_file() else None
        while todo:
            module=todo.pop();p=path(module)
            if p is None or p in seen:continue
            seen.add(p);self.assertLessEqual(len(seen),384);self.assertIn(p.relative_to(root).as_posix(),pins)
            package=module if p.name=='__init__.py' else module.rpartition('.')[0]
            for node in ast.walk(ast.parse(p.read_text())):
                if isinstance(node,ast.Import):todo.extend(a.name for a in node.names)
                elif isinstance(node,ast.ImportFrom):
                    base='.'.join(package.split('.')[:len(package.split('.'))-node.level+1]) if node.level else ''
                    base='.'.join(x for x in (base,node.module) if x);todo.append(base)
                    todo.extend(base+'.'+a.name for a in node.names if a.name!='*')
            todo.extend('.'.join(module.split('.')[:i]) for i in range(1,len(module.split('.'))))
        for p in root.rglob('*.schema.json'):self.assertIn(p.relative_to(root).as_posix(),pins)
        with patch.object(api,'_IMPORTED_IMPLEMENTATION','sha256:'+'0'*64),self.assertRaises(evidence.CandidateEvidenceError):
            api._current(api.implementation_identity())

    def test_original_golden_mana_and_segmentation_replay_interfaces(self):
        import test_candidate_abilities as original
        case=original.CandidateAbilityTests('test_predecessor_golden_report_and_native_replay_are_unchanged')
        case.setUp()
        try:case.test_predecessor_golden_report_and_native_replay_are_unchanged()
        finally:case.doCleanups()

    def test_retained_rules_gaps_owner_requirements_and_authority_holds(self):
        load_rules_reasoner(review_root=guard.ROOT/'reference-reviews',expected_context_id=CONTEXT_ID)
        self.assertEqual(len(CONTEXT_REFERENCES),24)
        self.assertFalse(set(CONTEXT_REFERENCES)&{'105.1','106.1a','106.1b'})
        vision=(guard.ROOT/'VISION.md').read_text();gov=(guard.ROOT/'docs/GOVERNANCE.md').read_text()
        for s in ('practical from an iPhone','bounded standing policies','cannot grant itself permissions'):self.assertIn(s,vision)
        self.assertIn('Decision 017 does not already authorize standing-policy execution',gov)
        doc=(guard.ROOT/'docs/CANDIDATE_MANA_COLOR_SELECTION_V1.md').read_text()
        for s in ('354 files','52 ASCII bytes','55 bytes','Actual private factual','requires review','pending interpretation-policy'):
            self.assertIn(s,doc)


if __name__=='__main__':unittest.main()
