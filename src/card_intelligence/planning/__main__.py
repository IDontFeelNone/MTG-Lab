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
    q = record['request']
    print(path, record['status'], '| hypothetical only | complete', record['complete'])
    print('Goals', show(q['goals']), 'Objective', show(q['objective']))
    print('Checked', record['evaluated'], show(record['counts']), 'Stop', record['stop'])
    print('Excluded orders', show(record['excluded_orders']), 'Obstacles', show(record['obstacles']))
    for index, plan in enumerate(record['plans']):
        print('Plan', index, 'best' if plan['id'] in record['best'] else '',
              ' -> '.join(plan['order'] + plan['goals']), 'score', plan['score'])
        print('  Choices', show(plan['bindings']), 'Modes', show(plan['modes']),
              'Additional targets', show(plan['targets']))
        print('  Released', show(plan['released']))
        print('  Payments', show(plan['allocation']['assignments']))
        print('  Left', show(plan['allocation']['remaining']), 'Taps', show(plan['tapped']),
              'Departures', show(plan['departed']))
    for index, example in enumerate(record['examples']):
        print('Other decision', index, show(example))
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
            sub.add_argument('--failure', action='store_true')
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
                    rows = result['examples' if args.failure else 'plans']
                    m.require(0 <= args.index < len(rows), 'INVALID_INDEX')
                    result = reports.detail(request, rows[args.index], verify=not args.failure)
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
