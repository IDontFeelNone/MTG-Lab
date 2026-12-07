"""Exact history, complete selected binding and finite successor reconstruction."""
import ast
from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest
from watchlist_preservation import preceding_bytes as watchlist_predecessor
from unittest.mock import patch

from canonical_import.mtgjson_factual import engine_binding
from card_intelligence import candidate_mana as mana
from card_intelligence import candidate_abilities as abilities
from card_intelligence import candidate_evidence_v2 as evidence
import private_factual_candidate_preservation as guard
from candidate_mana_costs_preservation import preceding_bytes as cost_predecessor


class PrivateFactualCandidatePreservationTests(unittest.TestCase):
    def test_all_twelve_eight_nine_bindings_and_authority_files_unchanged(self):
        data=guard.ledger()
        for name,pin in data['unchanged'].items():self.assertEqual(guard.pin(watchlist_predecessor(name,(guard.ROOT/name).read_bytes())),pin,name)
        self.assertEqual(len(engine_binding()),12);self.assertEqual(len(mana._CODE),8);self.assertEqual(len(abilities._CODE),9)
        for name,sha in engine_binding().items():self.assertEqual(data['unchanged']['src/'+name]['sha256'],sha)
        self.assertEqual(mana._IMPORTED_CODE,data['mana_implementation_id'])
        self.assertEqual(abilities._IMPORTED_CODE,data['segmentation_implementation_id'])

    def test_exact_named_successors_reconstruct_pinned_predecessors(self):
        for name,row in guard.ledger()['replacements'].items():
            raw=cost_predecessor(name,(guard.ROOT/name).read_bytes());self.assertEqual(guard.pin(raw),row['new'])
            old=guard.preceding_bytes(name,raw);self.assertEqual(guard.pin(old),row['old'])
            self.assertEqual(guard.preceding_bytes(name,old),old)
            for other in (raw+b'future',raw[:-1],b'X'+raw[1:],bytearray(raw),None):
                with self.subTest(name=name),self.assertRaises(AssertionError):guard.preceding_bytes(name,other)

    def test_finite_additions_reject_modified_files_symlinks_and_executable_modes(self):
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

    def test_coherent_ledger_edits_cannot_rebaseline_historical_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'ledger';p.write_bytes(guard.LEDGER.read_bytes()+b' ')
            with patch.object(guard,'LEDGER',p),self.assertRaises(AssertionError):guard.ledger()
        altered=deepcopy(guard.ledger());name='docs/ROADMAP.md'
        altered['replacements'][name]['edit']['old']='fabricated predecessor'
        with patch.object(guard,'ledger',return_value=altered),self.assertRaises(AssertionError):
            guard.preceding_bytes(name,(guard.ROOT/name).read_bytes())

    def test_selected_dependency_inventory_covers_static_local_import_closure(self):
        root=guard.ROOT/'src';todo=['card_intelligence.candidate_evidence_v2','card_intelligence.candidate_snapshot'];seen=set()
        inventory=evidence.dependency_inventory()
        def path(module):
            p=root.joinpath(*module.split('.'))
            return p.with_suffix('.py') if p.with_suffix('.py').is_file() else p/'__init__.py' if (p/'__init__.py').is_file() else None
        while todo:
            module=todo.pop();p=path(module)
            if p is None or p in seen:continue
            seen.add(p);self.assertLessEqual(len(seen),384)
            self.assertIn(p.relative_to(root).as_posix(),inventory)
            package=module if p.name=='__init__.py' else module.rpartition('.')[0]
            for node in ast.walk(ast.parse(p.read_text())):
                if isinstance(node,ast.Import):todo.extend(a.name for a in node.names)
                elif isinstance(node,ast.ImportFrom):
                    base='.'.join(package.split('.')[:len(package.split('.'))-node.level+1]) if node.level else ''
                    base='.'.join(x for x in (base,node.module) if x);todo.append(base)
                    todo.extend(base+'.'+a.name for a in node.names if a.name!='*')
            todo.extend('.'.join(module.split('.')[:i]) for i in range(1,len(module.split('.'))))
        for p in root.rglob('*.schema.json'):self.assertIn(p.relative_to(root).as_posix(),inventory)
        self.assertIn('production_evidence/automatic_updates.py',inventory)
        self.assertIn('providers/mtgjson/oracle_evidence.py',inventory)
        self.assertIn('repository/factual_snapshot.py',inventory)
        self.assertIn('card_rules_pilot/land_context.py',inventory)
        with patch.object(evidence,'_IMPORTED_IMPLEMENTATION','sha256:'+'0'*64):
            self.assertNotEqual(evidence.implementation_identity(),evidence._IMPORTED_IMPLEMENTATION)

    def test_product_requirements_and_hold_remain_explicit(self):
        vision=(guard.ROOT/'VISION.md').read_text();governance=(guard.ROOT/'docs/GOVERNANCE.md').read_text()
        for phrase in ('practical from an iPhone','bounded standing policies','cannot grant itself permissions'):self.assertIn(phrase,vision)
        self.assertIn('Decision 017 does not already authorize standing-policy execution',governance)
        status=(guard.ROOT/'docs/PROJECT_STATUS.md').read_text();self.assertIn('admission stays HOLD',status)


if __name__=='__main__':unittest.main()
