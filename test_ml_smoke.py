"""Smoke tests only: injected predictor is NOT the real Chronos model."""
from pathlib import Path
import tempfile
import unittest
import pandas as pd
from app.ml.datahandler import prepare_forecast_data
from app.ml.stockhandler import load_stock_and_pricing, build_financial_report
from app.ml.forecast import run_forecast

class StubPipeline:
    def __init__(self): self.calls = []
    def predict_df(self, df, prediction_length, quantile_levels, **kwargs):
        self.calls.append((prediction_length, quantile_levels))
        rows = []
        for item, g in df.groupby('item_id'):
            for t in pd.date_range(g.timestamp.max()+pd.Timedelta(days=7), periods=prediction_length, freq='W'):
                rows.append(dict(item_id=item, timestamp=t, predictions=10., **{'0.1':8., '0.5':10., '0.9':12.}))
        return pd.DataFrame(rows)

class TestML(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sales = Path(self.tmp.name)/'sales.csv'
        self.stock = Path(self.tmp.name)/'stock.csv'
        pd.DataFrame({'Date':pd.date_range('2024-01-07',periods=20,freq='W'), 'Store ID':'S001','Product ID':'P0001','Units Sold':10}).to_csv(self.sales,index=False)
        pd.DataFrame({'Store ID':['S001'],'Product ID':['P0001'],'Current Stock':['20'],'Cost Price':['₹1,000'],'Sale Price':['1500']}).to_csv(self.stock,index=False)
    def test_sales(self):
        df,horizon,_ = prepare_forecast_data(str(self.sales),5,'standard','W')
        self.assertEqual(len(df),20)
        self.assertEqual(horizon,4)
        self.assertEqual(df.target.sum(),200)
    def test_stock(self):
        stock = load_stock_and_pricing(str(self.stock))
        self.assertEqual(stock.item_id.iloc[0],'S001_P0001')
        forecast = pd.DataFrame({'item_id':['S001_P0001'],'expected_demand':[40],'safe_stock_90pct':[48]})
        report,kpis = build_financial_report(forecast,stock)
        self.assertEqual(report.target_stock.iloc[0],44)
        self.assertEqual(report.units_to_order.iloc[0],24)
        self.assertEqual(kpis['total_expected_profit'],20000)
    def test_forecast(self):
        pipeline = StubPipeline()
        report = run_forecast(str(self.sales),str(self.stock),pipeline=pipeline)
        self.assertEqual(pipeline.calls,[(12,[.1,.5,.9]),(4,[.1,.5,.9])])
        self.assertEqual(report['config']['backtest_accuracy_pct'],100)
        self.assertEqual(len(report['store_weekly_forecast']),4)
        self.assertEqual(report['items'][0]['units_to_order'],24)
    def test_no_stock(self):
        report = run_forecast(str(self.sales),pipeline=StubPipeline())
        self.assertIsNone(report['kpis'])
        self.assertFalse(report['financial_report_available'])
        self.assertEqual(len(report['reorder_plan']),1)

if __name__ == '__main__': unittest.main()
