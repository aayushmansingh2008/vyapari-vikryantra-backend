from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_current_user
from app.main import app
from app.routers import forecast as module
from test_ml_smoke import StubPipeline
from app.ml.forecast import run_forecast

HEADERS = {"Origin": "http://127.0.0.1:8000"}
SALES = "Date,Product ID,Units Sold\n" + "\n".join(f"2024-{m:02d}-{d:02d},P1,10" for m in range(1,6) for d in (1,8,15,22))
STOCK = "Product ID,Current Stock,Cost Price,Sale Price\nP1,20,100,150\n"

@pytest.fixture
def api(monkeypatch):
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(username="test_customer")
    paths = []
    def predict(sales_file, stock_file, source_type, user_meta):
        paths.append(Path(sales_file))
        return run_forecast(sales_file, stock_file, source_type, user_meta, pipeline=StubPipeline())
    monkeypatch.setattr(module, "run_forecast", predict)
    try:
        with TestClient(app, headers=HEADERS) as client:
            yield client, paths
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_forecast_without_stock(api):
    client, paths = api
    response = client.post('/forecast/run', files={'sales': ('sales.csv', SALES, 'text/csv')})
    assert response.status_code == 200, response.text
    report = response.json()
    assert len(report['store_weekly_forecast']) == 4
    assert report['financial_report_available'] is False
    assert report['user']['username'] == 'test_customer'
    assert response.headers['cache-control'] == 'no-store'
    assert not paths[0].exists()


def test_forecast_with_stock(api):
    client, _ = api
    response = client.post('/forecast/run', files={'sales': ('sales.csv', SALES), 'stock': ('stock.csv', STOCK)})
    assert response.status_code == 200, response.text
    assert response.json()['financial_report_available'] is True


def test_invalid_extension(api):
    client, _ = api
    assert client.post('/forecast/run', files={'sales': ('sales.txt', SALES)}).status_code == 422


def test_missing_login():
    with TestClient(app, headers=HEADERS) as client:
        assert client.post('/forecast/run', files={'sales': ('sales.csv', SALES)}).status_code == 401


def test_untrusted_origin(api):
    client, _ = api
    assert client.post('/forecast/run', headers={'Origin': 'https://untrusted.example'}, files={'sales': ('sales.csv', SALES)}).status_code == 403
