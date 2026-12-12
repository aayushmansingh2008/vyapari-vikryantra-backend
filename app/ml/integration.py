"""API presentation and validation only; does not change Chronos or stock formulas."""
from math import isfinite
import re

COMPANY_FIELDS = {'company_name': 100, 'gstin': 15, 'contact_number': 32, 'email': 100, 'address': 150}


def company_metadata(values):
    result = {}
    for key, limit in COMPANY_FIELDS.items():
        value = values.get(key)
        if value is None or value == '':
            continue
        if not isinstance(value, str):
            raise ValueError(f'Invalid {key}')
        value = ' '.join(value.split())
        if not value:
            continue
        if len(value) > limit:
            raise ValueError(f'{key} must be at most {limit} characters')
        if key == 'gstin':
            value = value.upper()
            if not re.fullmatch(r'[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]', value):
                raise ValueError('GSTIN must have a valid 15-character format')
        result[key] = value
    return result


def validate_financial_output(result):
    """Reject partial joins; add a weighted aggregate margin using original KPIs."""
    if not result['financial_report_available']:
        return result
    forecast_ids = {row['item_id'] for row in result['reorder_plan']}
    stock_ids = {row['item_id'] for row in result['items']}
    missing = sorted(forecast_ids - stock_ids)
    if missing:
        raise ValueError('Missing stock/pricing data for forecast item IDs: ' + ', '.join(missing))
    for row in result['items']:
        for key in ('current_stock', 'cost_price', 'sale_price'):
            val = row[key]
            if not isinstance(val, (int, float)) or not isfinite(val) or val < 0:
                raise ValueError(f'Invalid {key} for {row["item_id"]}: use nonnegative numbers')
    kpis = result['kpis']
    revenue = kpis['total_expected_revenue']
    profit = kpis['total_expected_profit']
    if not all(isinstance(x, (int, float)) and isfinite(x) for x in (revenue, profit)):
        raise ValueError('Financial totals are not finite')
    kpis['overall_profit_margin_pct'] = round(profit / revenue * 100, 2) if revenue > 0 else 0.0
    return result
