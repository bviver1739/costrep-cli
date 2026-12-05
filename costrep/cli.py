'''Command line entry point for costrep.'''

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .report import aggregate, as_json, load_prices, read_usage, render_report, totals_by


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='costrep',
        description='Aggregate token usage into cost tables.',
    )
    parser.add_argument('usage', type=Path, help='JSONL usage log')
    parser.add_argument('--prices', type=Path, required=True, help='JSON price table')
    parser.add_argument('--json', action='store_true', help='emit JSON instead of text tables')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        prices = load_prices(args.prices)
        records = read_usage(args.usage)
        rows = aggregate(records, prices)
        daily = totals_by(rows, 'day')
        by_model = totals_by(rows, 'model')
    except (OSError, ValueError) as exc:
        print(f'costrep: {exc}', file=sys.stderr)
        return 2
    if args.json:
        print(as_json(rows, daily, by_model))
    else:
        print(render_report(rows, daily, by_model))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
