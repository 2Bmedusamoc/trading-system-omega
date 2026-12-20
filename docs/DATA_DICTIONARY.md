# Data dictionary

## Canonical OHLCV frame (in memory / `data/processed/<id>.parquet`)
| Field | Type | Meaning |
|---|---|---|
| `timestamp` (index) | datetime64, tz-naive | Session date in the dataset's declared timezone |
| `open`,`high`,`low`,`close` | float64 > 0 | Prices in `currency`, adjusted per `adjustment` |
| `volume` | float64 ≥ 0 | Units traded in the bar |

DuckDB view `bars` (via `DatasetStore.query`) = all processed files in long format with an extra
`dataset_id` column.

## DatasetMetadata (`data/metadata/<id>.json`)
`dataset_id`, `instrument`, `source`, `source_path`, `timezone`, `currency`, `frequency` (`1D`),
`adjustment` (`none|split|split_dividend|unknown|synthetic`), `data_license`, `dataset_version`,
`retrieved_at`, `imported_at`, `start`, `end`, `n_rows`, `fingerprint` (SHA-256 of canonical
values), `raw_fingerprint` (SHA-256 of the source file), `validation_status`,
`validation_summary`, `transformations[]` (step, description, rows_affected, at), `limitations[]`.

## Backtest state (`experiments/results/<id>/state.parquet`)
`cash`, `position_qty`, `position_value`, `equity`, `weight` (actual, at close),
`target_weight` (strategy request), `approved_weight` (after risk engine).

## Fills (`fills.parquet`)
`timestamp` (execution bar), `decision_timestamp` (signal bar), `side`, `quantity`,
`reference_price` (open), `fill_price` (after hypothetical spread/slippage), `commission`,
`notional`, `impact_cost`.

## Experiment record (`record.json`, index `registry.jsonl`)
ID, timestamps, strategy, hypothesis, dataset id + fingerprint, full config, period, metrics +
notes, benchmark metrics, halted flag + diagnostic, provenance (software versions, git commit,
cost/execution assumptions), status, conclusion, limitations.
