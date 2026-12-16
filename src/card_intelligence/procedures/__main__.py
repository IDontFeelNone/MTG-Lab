"""Read-only mechanical hypotheses, comparisons and exact replay."""
import argparse
import json
import sys

from card_rules_pilot import contract
from ..state_mana import model
from . import coverage, reports


def _explain(path, record):
    def show(data):
        return json.dumps(data, sort_keys=True, separators=(',', ':'))
    request = record['request']
    p = request['proposal']
    print(f"{path} | {request['actor']} proposes {p['kind']} of {p['object']} | {record['status']}")
    print('Hypothetical only. No payment, activation or casting performed.')
    print('Objects', show(request['state']['objects']))
    for source in record['sources']:
        print('Tap', source['object'], 'pay', show(source['cost']), 'route',
              source['timing']['decision'] if source['timing'] else 'ordinary priority')
        for row in source['production']['alternatives']:
            print('  choices', show(row['bindings']), 'gross', show(row['totals']))
    for check in record['checks']:
        if check['status'] != 'YES':
            print('Check', show(check))
    for row in record['alternatives']:
        print(row['status'], 'choices', show(row['bindings']), 'modes', show(row['modes']))
        print('  known demands', show(row['known_demands']))
        if row['allocation']:
            print('  assignment', show(row['allocation']))
        print('  consequence', show(row['conditional_consequence']))
    print('Dependencies', show(record['dependencies']))
    print('Replay with the original request and saved evaluate output using --expected-id',
          record['report_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('coverage')
    for name in ('evaluate', 'explain', 'compare', 'replay'):
        sub = commands.add_parser(name)
        sub.add_argument('request')
        if name == 'compare':
            sub.add_argument('other')
        if name == 'replay':
            sub.add_argument('report')
            sub.add_argument('--expected-id', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'coverage':
            result = coverage.comparison()
        else:
            request = contract.read_json(args.request, limit=model.REQUEST_BYTES)
            if args.command == 'replay':
                saved = contract.read_json(args.report, limit=model.REPORT_BYTES)
                result = reports.replay(request, saved, expected_id=args.expected_id)
            else:
                result = reports.evaluate(request)
                if args.command in ('explain', 'compare'):
                    other = (reports.evaluate(contract.read_json(args.other, limit=model.REQUEST_BYTES))
                             if args.command == 'compare' else None)
                    _explain(args.request, result)
                    if other:
                        _explain(args.other, other)
                    return 0
        sys.stdout.buffer.write(contract.canonical(result))
    except (ValueError, OSError) as error:
        print(getattr(error, 'code', 'INPUT_OR_BINDING_REFUSED'), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
