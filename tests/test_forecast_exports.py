from io import BytesIO
from openpyxl import load_workbook
from fastapi.testclient import TestClient
from app.main import app
from test_forecast_api import api, SALES, STOCK, HEADERS


def report(client, stock=False):
    files = {'sales': ('sales.csv', SALES)}
    if stock:
        files['stock'] = ('stock.csv', STOCK)
    response = client.post('/forecast/run', files=files)
    assert response.status_code == 200, response.text
    return response.json()


def test_pdf(api, monkeypatch):
    client, _ = api
    data = report(client)
    def fail(*args, **kwargs): raise AssertionError('Model must not rerun')
    monkeypatch.setattr('app.routers.forecast.run_forecast', fail)
    response = client.post('/forecast/export/pdf', json=data)
    assert response.status_code == 200, response.text
    assert response.content.startswith(b'%PDF')
    assert 'forecast_report.pdf' in response.headers['content-disposition']


def test_excel(api):
    client, _ = api
    data = report(client)
    response = client.post('/forecast/export/excel', json=data)
    assert response.status_code == 200, response.text
    wb = load_workbook(BytesIO(response.content))
    assert wb.sheetnames == ['Summary','Weekly demand','Selected item forecast','Reorder plan','Backtest']
    assert wb['Weekly demand']['B2'].value == data['store_weekly_forecast'][0]['store_expected_sales']


def test_financial_exports(api):
    client, _ = api
    data = report(client, stock=True)
    assert client.post('/forecast/export/pdf', json=data).status_code == 200
    response = client.post('/forecast/export/excel', json=data)
    assert response.status_code == 200, response.text
    wb = load_workbook(BytesIO(response.content))
    assert wb['Financial details']['F2'].value == data['items'][0]['expected_revenue']


def test_missing_auth():
    with TestClient(app, headers=HEADERS) as client:
        for ext in ['pdf','excel']:
            assert client.post('/forecast/export/'+ext,json={}).status_code == 401


def test_invalid_forecast(api):
    client, _ = api
    data = report(client)
    data['store_weekly_forecast'][0]['store_expected_sales'] = 'fake'
    assert client.post('/forecast/export/excel',json=data).status_code == 422


def test_spreadsheet_injection(api):
    client, _ = api
    data = report(client)
    data['reorder_plan'][0]['item_id'] = '=1+1'
    response = client.post('/forecast/export/excel',json=data)
    assert response.status_code == 200, response.text
    cell = load_workbook(BytesIO(response.content))['Reorder plan']['A2']
    assert cell.value == '=1+1' and cell.data_type == 's'
