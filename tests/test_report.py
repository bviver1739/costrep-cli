import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from costrep.cli import main
from costrep.models import Price, UsageRecord
from costrep.report import aggregate, load_prices, read_usage, render_report, totals_by


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding='utf-8')
        return path

    def test_load_prices_and_usage(self):
        prices = self.write(
            'prices.json',
            json.dumps({'model-a': {'input_per_million': 1.0, 'output_per_million': 2.0}}),
        )
        usage = self.write(
            'usage.jsonl',
            json.dumps(
                {'day': '2024-01-01', 'model': 'model-a', 'input_tokens': 1000000, 'output_tokens': 500000}
            )
            + chr(10),
        )
        price_book = load_prices(prices)
        records = read_usage(usage)
        self.assertEqual(price_book['model-a'].input_per_million, 1.0)
        self.assertEqual(records[0].output_tokens, 500000)

    def test_aggregate_groups_by_day_and_model(self):
        records = [
            UsageRecord('2024-01-01', 'model-a', 1_000_000, 0),
            UsageRecord('2024-01-01', 'model-a', 500_000, 500_000),
            UsageRecord('2024-01-02', 'model-b', 0, 1_000_000),
        ]
        prices = {
            'model-a': Price(1.0, 2.0),
            'model-b': Price(3.0, 4.0),
        }
        rows = aggregate(records, prices)
        self.assertEqual([row.model for row in rows], ['model-a', 'model-b'])
        self.assertAlmostEqual(rows[0].cost_usd, 2.5)
        self.assertAlmostEqual(rows[1].cost_usd, 4.0)

    def test_totals_and_render(self):
        records = [
            UsageRecord('2024-01-01', 'model-a', 1_000_000, 0),
            UsageRecord('2024-01-02', 'model-a', 0, 1_000_000),
        ]
        rows = aggregate(records, {'model-a': Price(1.0, 2.0)})
        daily = totals_by(rows, 'day')
        by_model = totals_by(rows, 'model')
        text = render_report(rows, daily, by_model)
        self.assertEqual(len(daily), 2)
        self.assertEqual(by_model[0].label, 'model-a')
        self.assertIn('daily totals', text)

    def test_missing_price_is_an_error(self):
        with self.assertRaises(ValueError):
            aggregate([UsageRecord('2024-01-01', 'model-z', 1, 1)], {})

    def test_cli_json_output(self):
        prices = self.write(
            'prices.json',
            json.dumps({'model-a': {'input_per_million': 1.0, 'output_per_million': 2.0}}),
        )
        usage = self.write(
            'usage.jsonl',
            json.dumps(
                {'day': '2024-01-01', 'model': 'model-a', 'input_tokens': 1000, 'output_tokens': 2000}
            )
            + chr(10),
        )
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([str(usage), '--prices', str(prices), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload['rows'][0]['input_tokens'], 1000)
        self.assertIn('daily', payload)

    def test_cli_reports_bad_usage(self):
        prices = self.write(
            'prices.json',
            json.dumps({'model-a': {'input_per_million': 1.0, 'output_per_million': 2.0}}),
        )
        usage = self.write('usage.jsonl', 'not json' + chr(10))
        err = io.StringIO()
        with redirect_stderr(err):
            code = main([str(usage), '--prices', str(prices)])
        self.assertEqual(code, 2)
        self.assertIn('line 1', err.getvalue())


if __name__ == '__main__':
    unittest.main()
