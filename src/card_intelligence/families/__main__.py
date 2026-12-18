"""Discover conditional futures and audit the exact history behind a result."""
import argparse
import sys

from card_rules_pilot import contract
from ..state_mana import model as m
from . import reports


def explain(r):
    print('Conditional hypothetical histories', r['status'], 'complete', r['complete'])
    print('Exact total', r['count'], 'found', r['found'], 'depths', r['depths'])
    print('Mandatory actions', r['mandatory'], 'best score', r['best_score'],
          'tied histories', r['best_count'])
    print('Nodes', len(r['nodes']), 'transitions', r['evaluated'], 'reused futures', r['hits'])
    print('Stop', r['stop'], 'gaps', r['gaps'], 'blocked attempts', r['obstacles'])
    if r['found']:
        page = reports.page(r['request'], best=r['complete'])
        path = page['witnesses'][0]
        print('One path, checkpoints at', path['reached'])
        for i, decision in enumerate(path['decisions'], 1):
            print(i, decision)
        print('Remaining lots', path['final']['pool'])
        print('Pending', path['final']['stack'])
        print('Repeated boundaries', reports.verify(r['request'], path)['repetitions'])
    print('Report ID', r['report_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('coverage')
    for name in ('evaluate', 'explain', 'page', 'detail', 'compare', 'replay'):
        sub = commands.add_parser(name)
        sub.add_argument('request')
        if name in ('page', 'detail'):
            sub.add_argument('index', type=int)
            sub.add_argument('--best', action='store_true')
        if name == 'page':
            sub.add_argument('--limit', type=int, default=1)
        if name == 'compare':
            sub.add_argument('horizon', type=int)
            sub.add_argument('options', nargs='+')
            sub.add_argument('--unsettled', action='store_true')
        if name == 'replay':
            sub.add_argument('report')
            sub.add_argument('--expected-id', required=True)

    args = parser.parse_args()
    try:
        if args.command == 'coverage':
            result = reports.coverage_panel()
        else:
            q = contract.read_json(args.request, limit=m.REQUEST_BYTES)
            if args.command == 'replay':
                saved = contract.read_json(args.report, limit=m.REPORT_BYTES)
                result = reports.replay(q, saved, expected_id=args.expected_id)
            elif args.command == 'compare':
                result = reports.compare(q, args.options, args.horizon, settled=not args.unsettled)
            elif args.command in ('page', 'detail'):
                result = reports.page(q, args.index, getattr(args, 'limit', 1), best=args.best)
                if args.command == 'detail':
                    result = reports.verify(q, result['witnesses'][0])
            else:
                result = reports.evaluate(q)
                if args.command == 'explain':
                    explain(result)
                    return 0
        sys.stdout.buffer.write(contract.canonical(result))
    except (OSError, ValueError) as exc:
        print(getattr(exc, 'code', 'INPUT_OR_BINDING_REFUSED'), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
