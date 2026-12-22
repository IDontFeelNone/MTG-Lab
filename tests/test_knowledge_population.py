"""Scryfall-shaped authored data only. No request, observation or real source access."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID

from private_research.scope import Refused
from research_knowledge import cards, local, population
from test_knowledge_policy import FIRST, NEXT, Host


def row(group, printing, name=None):
    return dict(object="card", oracle_id=str(UUID(int=1_000_000 + group)),
                id=str(UUID(int=printing)), name=name or f"Beacon {group}",
                layout="normal", set="bcn", lang="en", collector_number=str(printing))


def as_data(rows):
    return json.dumps(rows, ensure_ascii=False).encode()


def analyze(rows, date=FIRST, **kw):
    return population.analyze(io.BytesIO(as_data(rows)), date, **kw)


class Populations(unittest.TestCase):
    def test_population_scale_and_candidate_binding(self):
        rows = [row(j, n) for j in range(1, 2001) for n in (2*j, 2*j+1)]
        result = analyze(rows, families={f"Beacon {n}": ["a", "b"] for n in range(1, 101)})
        self.assertEqual(result.report(), dict(
            records=4000, identified_cards=2000, distinct_printings=4000, unlinked_rows=0,
            supported_groups=2000, eligible_printings=4000, excluded_rows=0, quarantined_groups=0,
            faces=2000, candidate_cards=100, candidate_families=2, semantic_acceptances=0, admitted=0))

    def test_reordering_multi_face_drift_and_reparenting(self):
        pair = [dict(row(1, i, "Light // Shade"), layout="transform",
                     card_faces=[dict(object="card_face", name=x) for x in ("Light", "Shade")])
                for i in (10, 11)]
        rows = pair + [row(2, 20), row(3, 30), row(4, 40)]
        first = analyze(rows)
        self.assertEqual(first.report()["faces"], 5)
        same = analyze(rows[::-1], NEXT)
        self.assertEqual(first.impact(same)["reusable_observations"], 4)
        self.assertEqual(first.impact(same)["invalidated_groups"], 0)
        revised = deepcopy(rows)
        revised[0]["card_faces"][1]["marker"] = "pulsed"
        revised[2] = row(5, 20)
        revised.append(row(3, 31))
        after = analyze(revised, NEXT)
        self.assertEqual(first.impact(after), dict(
            added_groups=1, removed_groups=1, changed_groups=2, reparented_printings=1,
            invalidated_groups=4, reusable_observations=1, updated_candidates=0,
            semantic_acceptances=0))
        self.assertEqual(after.report()["eligible_printings"], 6)
        with self.assertRaises(Refused):
            after.impact(first)
        pair[0]["card_faces"][1]["name"] = "replacement"
        report = analyze(rows).report()
        self.assertEqual((report["quarantined_groups"], report["excluded_rows"]), (1, 2))

    def test_conflict_propagates_to_whole_groups(self):
        base = [row(1, 10), row(1, 11), row(2, 20), row(3, 30)]
        for conflict in (row(2, 10), row(2, 21, "Beacon 1"),
                         dict(row(2, 21), collector_number="10"),
                         dict(row(2, 21), id=base[0]["oracle_id"])):
            for source in (base+[conflict], [conflict]+base):
                report = analyze(source).report()
                self.assertEqual(report["supported_groups"], 1)
                self.assertEqual(report["eligible_printings"], 1)
                self.assertEqual(report["quarantined_groups"], 2)
        base[0]["oracle_id"] = None
        report = analyze(base).report()
        self.assertEqual(report["unlinked_rows"], 1)
        self.assertEqual(report["eligible_printings"], 2)

    def test_bounded_stream_and_ambiguous_payloads(self):
        unit = as_data([dict(row(1, 1), detail="β"*60000)])
        self.assertEqual(population.analyze(io.BytesIO(unit), FIRST).report()["records"], 1)
        for bad in (unit[:-1], unit+b"[]", unit[:-1]+b",]", unit.replace(b'"id":', b'"id":0,"id":'),
                    b"[]", b"\xff", b"[null]", b"[{}]", as_data([dict(row(2, 1), id=True)]),
                    as_data([dict(row(2, 1), ratio=float("nan"))])):
            with self.assertRaises(Refused):
                population.analyze(io.BytesIO(bad), FIRST)
        with patch.object(population, "ROW", 4096), self.assertRaises(Refused):
            population.analyze(io.BytesIO(unit), FIRST)
        with patch.object(population, "MAX_GROUPS", 1), self.assertRaises(Refused):
            analyze([row(1, 1), row(2, 2)])
        with patch.object(population, "MAX_PRINTINGS", 1), self.assertRaises(Refused):
            analyze([row(1, 1), row(1, 2)])

    def test_complete_payload_and_local_family_join(self):
        # Authored shape and dummy UUIDs with a research subject's name.
        # This is not evidence of a provider Printing or actual Card identity.
        marker = "orchid-glass"
        old = [dict(row(1, 10, "Sol Ring"), oracle_text=marker), row(2, 20)]
        revised = [dict(old[0], oracle_text=marker+"-edited"), old[1]]
        with tempfile.TemporaryDirectory() as temp:
            host = Host(temp, "scryfall", {FIRST: as_data(old), NEXT: as_data(revised)})
            inventory = sorted(Path(temp).rglob("*"))
            with host.home():
                report = local.inspect_release("scryfall", NEXT, previous=FIRST)
            self.assertEqual(inventory, sorted(Path(temp).rglob("*")))
            self.assertNotIn(marker, json.dumps(report))
            self.assertNotIn("Sol Ring", json.dumps(report))
            self.assertEqual(report["current"]["candidate_cards"], 1)
            self.assertEqual(report["current"]["admitted"], 0)
            self.assertEqual(report["impact"]["invalidated_groups"], 1)
            self.assertEqual(report["impact"]["updated_candidates"], 1)
            self.assertEqual(report["impact"]["reusable_observations"], 1)
            self.assertEqual(report["current"], analyze(revised, NEXT, families=cards.families()).report())


def scale_probe():
    """Optional clean, full profile. Two authored streams, no source acquisition."""
    import resource
    import time

    def array(change):
        out = io.BytesIO()
        out.write(b"[")
        for i in range(250_000):
            if i:
                out.write(b",")
            rec = row(i // 5 + 1, i + 1)
            rec["extra"] = ("p" if change and i % 250 == 0 else "r") * 512
            out.write(as_data(rec))
        out.write(b"]")
        return out.getvalue()

    with tempfile.TemporaryDirectory() as temp:
        host = Host(temp, "scryfall", {FIRST: array(False), NEXT: array(True)})
        size = sum(file.stat().st_size for file in host.inputs.iterdir())
        with host.home():
            start = time.monotonic()
            result = local.inspect_release("scryfall", NEXT, previous=FIRST)
            wall = time.monotonic() - start
        if (result["current"]["supported_groups"] != 50_000
                or result["current"]["eligible_printings"] != 250_000
                or result["impact"]["invalidated_groups"] != 1_000
                or result["impact"]["reusable_observations"] != 49_000):
            raise AssertionError("unexpected population totals")
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        print(dict(aggregate=result, bytes=size, elapsed=wall, worker_kib=usage.ru_maxrss,
                   worker_cpu=usage.ru_utime+usage.ru_stime))


if __name__ == "__main__":
    scale_probe()
