"""Read-only qualification and exact replay for original hypotheses."""
import argparse
import sys

from card_rules_pilot import contract
from ..state_mana import model
from . import reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('evaluate').add_argument('request')
    replay = commands.add_parser('replay')
    replay.add_argument('request')
    replay.add_argument('report')
    replay.add_argument('--expected-id', required=True)
    args = parser.parse_args()
    try:
        request = contract.read_json(args.request, limit=model.REQUEST_BYTES)
        if args.command == 'evaluate':
            result = reports.evaluate(request)
        else:
            saved = contract.read_json(args.report, limit=model.REPORT_BYTES)
            result = reports.replay(request, saved, expected_id=args.expected_id)
    except (ValueError, OSError) as error:
        print(getattr(error, 'code', 'INPUT_OR_BINDING_REFUSED'), file=sys.stderr)
        return 2
    sys.stdout.buffer.write(contract.canonical(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
