"""Safe public scenarios only. For signed private study use research_knowledge.local."""
import argparse
import json
from collections import Counter

from . import applicability, cards, discovery, examples, policy


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("question", choices=(*examples.EXAMPLES, "screen", "inventory", "policy"))
    p.add_argument("--full", action="store_true", help="show full evidence")
    p.add_argument("--index", type=int, help="select one first-hit history by zero-based rank")
    p.add_argument("--check", help="require a retained report identity")
    args = p.parse_args()
    name = args.question
    if name not in examples.EXAMPLES and (args.index is not None or args.check is not None):
        p.error("index and check require a named interaction")
    if name == "policy":
        evidence = policy.decisions()
    elif name == "inventory":
        inventory = cards.inventory()
        evidence = inventory if args.full else dict(
            cards=len(inventory), assumptions=Counter(r['provenance'] for r in inventory.values()),
            family_subjects=Counter(k for r in inventory.values() for k in r["families"]),
            current_source_verified=0, gameplay=False)
    else:
        q = examples.sample("coffers" if name == "screen" else name)
        if name == "screen":
            q["state"]["sink"] = 0
            del q["goals"]["spend"]
        result = discovery.compare(q, index=args.index)
        if args.check:
            discovery.replay(q, result, expected_id=args.check)
        if name == "screen":
            evidence = applicability.after(q, result, result["report_id"], "tap")
        elif args.full:
            evidence = dict(request=q, report=result)
        else:
            evidence = {k: result[k] for k in (
                "authority", "complete", "gaps", "stop", "counts", "prefix_count", "index",
                "jointly", "separately", "examples", "metrics", "report_id")}
            witness = result["witness"]
            if witness:
                def brief(row):
                    return {k: v for k, v in row.items() if k in (
                        "op", "effect", "player", "object", "target", "kind", "outcome",
                        "sacrifice", "payment")}
                evidence["opening"] = list(map(brief, witness["prefix"]))
                evidence["alternatives"] = {
                    k: list(map(brief, path)) for k, path in witness["routes"].items()}
    print(json.dumps(evidence, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
