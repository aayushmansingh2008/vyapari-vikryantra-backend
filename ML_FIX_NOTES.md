# Step 1: ML runtime patch

Extract this archive into the existing business-analytics-backend root. It adds app/ml, requirements-ml.txt, the supplied retail sample CSV and a smoke-test file. It does not replace existing backend files or the source ML ZIP.

## Run in PowerShell from backend root

```powershell
python -m pip install -r requirements-ml.txt
python -m unittest -q test_ml_smoke
python -m app.ml.forecast --sales ml_samples/retail_store_inventory.csv
```

The last command loads the original Chronos-2-small CPU model (first run needs network and model download) and writes dashboard_report.json. For financial output supply a real stock table with matching IDs and current stock, cost price and sale price, for example:

```powershell
python -m app.ml.forecast --sales ml_samples/retail_store_inventory.csv --stock stock_summary.csv
```

## Scope
- Fixed misspelled attributes, headers, identifiers, stock ID separator mismatch, missing JSON import, inconsistent safety-stock column references, date serialization and invalid JSON scalars.
- Added required-column and empty-data validation and parameterized paths; finance is explicitly unavailable when a stock file is not supplied. No invented cost data.
- The active workflow retains original model ID, CPU, top 5 items, weekly aggregation, 12-week holdout, 4-week forecast, 0.1/0.5/0.9 quantiles, target-stock averaging, profit/reorder calculations, and original accuracy formula. The unused top-15 config in the old script did not govern the forecast; actual top-5 behavior is preserved.
- Kept the original weekly reindexing policy: it may omit the latest partial week. Kept stock aggregation and header matching policies. Store-wide totals actually represent the selected top five series, not all inventory. These are methodology caveats to discuss rather than silently change.
- Legacy exploratory script restores dataframe initialization and retains its original 30 weekly prediction steps (its old 30D label is misleading). Active application should use forecast.py instead.
- Smoke tests use a deterministic test double ONLY in the test module, not in production. Both supplied retail CSV and Tally DayBook.xlsx parsed successfully in this environment; real Chronos inference was not executed here because the Chronos library/model weights were unavailable. No model accuracy is verified. The retail CSV lacks explicit cost price, and the original stock_summary.csv is absent.
- FastAPI routing, authentication and report export integration are the next step, not included in this patch.
