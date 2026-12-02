'''Load usage logs and build cost tables.'''

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .models import CostRow, Price, TotalRow, UsageRecord


def load_prices(path: Path) -> dict[str, Price]:
    raw = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(raw, dict):
        raise ValueError('prices file must contain a JSON object')
    prices: dict[str, Price] = {}
    for model, payload in raw.items():
        if not isinstance(payload, dict):
            raise ValueError(f'price for {model!r} must be an object')
        try:
            input_rate = float(payload['input_per_million'])
            output_rate = float(payload['output_per_million'])
        except KeyError as exc:
            raise ValueError(f'price for {model!r} is missing {exc.args[0]}') from exc
        except (TypeError, ValueError) as exc:
            raise ValueError(f'price for {model!r} has a non-numeric rate') from exc
        if input_rate < 0 or output_rate < 0:
            raise ValueError(f'price for {model!r} cannot be negative')
        prices[str(model)] = Price(input_rate, output_rate)
    if not prices:
        raise ValueError('prices file is empty')
    return prices


def _token(value: object, field: str, line_no: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f'line {line_no}: {field} must be a non-negative integer')
    return value


def read_usage(path: Path) -> list[UsageRecord]:
    records: list[UsageRecord] = []
    with path.open(encoding='utf-8') as handle:
        for line_no, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f'line {line_no}: invalid JSON') from exc
            if not isinstance(payload, dict):
                raise ValueError(f'line {line_no}: usage row must be an object')
            day = payload.get('day')
            model = payload.get('model')
            if not isinstance(day, str) or not day:
                raise ValueError(f'line {line_no}: day must be a non-empty string')
            if not isinstance(model, str) or not model:
                raise ValueError(f'line {line_no}: model must be a non-empty string')
            records.append(
                UsageRecord(
                    day=day,
                    model=model,
                    input_tokens=_token(payload.get('input_tokens'), 'input_tokens', line_no),
                    output_tokens=_token(payload.get('output_tokens'), 'output_tokens', line_no),
                )
            )
    if not records:
        raise ValueError('usage log contains no records')
    return records


def aggregate(records: Iterable[UsageRecord], prices: dict[str, Price]) -> list[CostRow]:
    buckets: dict[tuple[str, str], list[float]] = {}
    for record in records:
        try:
            price = prices[record.model]
        except KeyError as exc:
            raise ValueError(f'missing price for model {record.model!r}') from exc
        key = (record.day, record.model)
        bucket = buckets.setdefault(key, [0, 0, 0.0])
        bucket[0] += record.input_tokens
        bucket[1] += record.output_tokens
        bucket[2] += price.cost_for(record)
    rows = [
        CostRow(day, model, int(values[0]), int(values[1]), values[2])
        for (day, model), values in buckets.items()
    ]
    return sorted(rows, key=lambda row: (row.day, row.model))


def totals_by(rows: Iterable[CostRow], field: str) -> list[TotalRow]:
    if field not in {'day', 'model'}:
        raise ValueError('field must be day or model')
    buckets: dict[str, list[float]] = {}
    for row in rows:
        label = getattr(row, field)
        bucket = buckets.setdefault(label, [0, 0, 0.0])
        bucket[0] += row.input_tokens
        bucket[1] += row.output_tokens
        bucket[2] += row.cost_usd
    totals = [
        TotalRow(label, int(values[0]), int(values[1]), values[2])
        for label, values in buckets.items()
    ]
    return sorted(totals, key=lambda row: row.label)


def _format_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(header) for header in headers]
    for cells in rows:
        for index, cell in enumerate(cells):
            widths[index] = max(widths[index], len(cell))
    lines = ['  '.join(header.ljust(widths[i]) for i, header in enumerate(headers))]
    lines.append('  '.join('-' * widths[i] for i in range(len(headers))))
    for cells in rows:
        lines.append('  '.join(cells[i].ljust(widths[i]) for i in range(len(headers))))
    return chr(10).join(lines)


def render_cost_table(rows: Iterable[CostRow], title: str) -> str:
    body = [
        [row.day, row.model, str(row.input_tokens), str(row.output_tokens), f'{row.cost_usd:.6f}']
        for row in rows
    ]
    return title + chr(10) + _format_table(['day', 'model', 'input', 'output', 'usd'], body)


def render_total_table(rows: Iterable[TotalRow], title: str, label: str) -> str:
    body = [
        [row.label, str(row.input_tokens), str(row.output_tokens), f'{row.cost_usd:.6f}']
        for row in rows
    ]
    return title + chr(10) + _format_table([label, 'input', 'output', 'usd'], body)


def render_report(rows: Iterable[CostRow], day_totals: Iterable[TotalRow], model_totals: Iterable[TotalRow]) -> str:
    return (chr(10) * 2).join(
        [
            render_cost_table(rows, 'usage by day and model'),
            render_total_table(day_totals, 'daily totals', 'day'),
            render_total_table(model_totals, 'model totals', 'model'),
        ]
    )


def as_json(rows: Iterable[CostRow], day_totals: Iterable[TotalRow], model_totals: Iterable[TotalRow]) -> str:
    payload = {
        'rows': [row.as_dict() for row in rows],
        'daily': [row.as_dict() for row in day_totals],
        'models': [row.as_dict() for row in model_totals],
    }
    return json.dumps(payload, indent=2, sort_keys=True)
