# costrep-cli

Reads JSONL token usage and prints per-day and per-model cost tables. Rates live in a JSON file as USD per million input and output tokens.

```sh
python -m costrep usage.jsonl --prices prices.json
```

A price file maps model names to `input_per_million` and `output_per_million` rates.

Add `--json` for machine-readable rows with `rows`, `daily`, and `models` arrays. Unknown models and malformed token counts fail with exit code 2.

Run tests with `python -m unittest discover -s tests`.
