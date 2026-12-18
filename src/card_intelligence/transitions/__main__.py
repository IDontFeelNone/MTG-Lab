"""Discover and independently check conditional mechanical plans from canonical JSON."""
import argparse
import json
import sys

from card_rules_pilot import contract
from ..state_mana import model as m
from . import reports


def explain(path, record):
    def show(data):
        return json.dumps(data, sort_keys=True, separators=(',', ':'))
    print(path, record['status'], '| hypothetical only | complete', record['complete'])
    print('Objective', show(record['request']['objective']))
    print('Transitions', record['evaluated'], 'Stop', record['stop'], 'Gaps', show(record['gaps']))
    print('Obstacles', show(record['obstacles']), 'Cuts', show(record['cuts']))
    for index, plan in enumerate(record['plans']):
        print('Plan', index, 'best' if plan['id'] in record['best'] else '', 'score', plan['score'])
        for d in plan['decisions']:
            print(' ', show(d))
        print('  Left', show(plan['final']['pool']), 'Pending', show(plan['final']['stack']))
    for example in record['samples']:
        print('Blocked', show(example))
    print('Replay ID', record['report_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('coverage')
    for name in ('evaluate', 'explain', 'compare', 'replay', 'changes', 'detail'):
        sub = commands.add_parser(name)
        sub.add_argument('request')
        if name in ('compare', 'changes'):
            sub.add_argument('other')
        if name == 'detail':
            sub.add_argument('index', type=int)
        if name == 'replay':
            sub.add_argument('report')
            sub.add_argument('--expected-id', required=True)
            sub.add_argument('--edits')

    args = parser.parse_args()
    def read(path):
        return contract.read_json(path, limit=m.REQUEST_BYTES)
    try:
        if args.command == 'coverage':
            result = reports.coverage_panel()
        else:
            request = read(args.request)
            if args.command == 'replay':
                saved = contract.read_json(args.report, limit=m.REPORT_BYTES)
                result = reports.replay(request, saved, expected_id=args.expected_id,
                                        edits=read(args.edits) if args.edits else None)
            elif args.command == 'changes':
                result = reports.changes(request, read(args.other))
            else:
                result = reports.evaluate(request)
                if args.command == 'detail':
                    rows = result['plans']
                    m.require(0 <= args.index < len(rows), 'INVALID_INDEX')
                    result = reports.detail(request, rows[args.index])
                if args.command in ('explain', 'compare'):
                    explain(args.request, result)
                    if args.command == 'compare':
                        explain(args.other, reports.evaluate(read(args.other)))
                    return 0
        sys.stdout.buffer.write(contract.canonical(result))
    except (OSError, ValueError) as exc:
        print(getattr(exc, 'code', 'INPUT_OR_BINDING_REFUSED'), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
