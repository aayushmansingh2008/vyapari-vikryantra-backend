from io import BytesIO
from datetime import datetime, timedelta

import pandas as pd
from openpyxl import load_workbook
from test_forecast_api import api, SALES, STOCK


def test_workspace(api):
    client, _ = api
    r = client.get('/forecast/workspace')
    assert r.status_code == 200
    assert 'Tally ERP Excel' in r.text and 'stock_template.csv' in r.text


def test_company_and_financial_margin(api):
    client, paths = api
    response = client.post('/forecast/run', files={'sales': ('custom-name.csv', SALES), 'stock': ('my-stock.csv', STOCK)}, data={'company_name':'Example & Co', 'gstin':'22AAAAA0000A1Z5','contact_number':'1234567890'})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['user']['company_name'] == 'Example & Co'
    assert result['kpis']['overall_profit_margin_pct'] == 33.33
    assert result['items'][0]['units_to_order'] == 24
    assert not paths[0].exists()
    pdf = client.post('/forecast/export/pdf',json=result)
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')
    excel = client.post('/forecast/export/excel',json=result)
    assert excel.status_code == 200, excel.text
    rows = dict(load_workbook(BytesIO(excel.content))['Summary'].values)
    assert rows['Company'] == 'Example & Co' and rows['GSTIN'] == '22AAAAA0000A1Z5'
    assert rows['Overall profit margin (%)'] == 33.33


def test_partial_stock_rejected(api):
    client, _ = api
    sales = SALES + '\n' + '\n'.join(line.replace(',P1,',',P2,') for line in SALES.splitlines()[1:])
    r=client.post('/forecast/run',files={'sales':('sales.csv',sales),'stock':('stock.csv',STOCK)})
    assert r.status_code == 422 and 'P2' in r.json()['detail']


def test_invalid_gstin(api):
    client, _ = api
    r=client.post('/forecast/run',files={'sales':('sales.csv',SALES)},data={'gstin':'bad'})
    assert r.status_code==422 and 'GSTIN' in r.json()['detail']


def test_tally_with_separate_stock(api):
    client, _ = api
    rows=[[datetime(2024,1,7)+timedelta(weeks=i),'P1',10,150,'V'+str(i),0,1500] for i in range(20)]
    file=BytesIO()
    pd.DataFrame(rows).to_excel(file,index=False,header=False,sheet_name='Sales Register')
    r=client.post('/forecast/run',data={'source_type':'tally'},files={'sales':('tally-new.xlsx',file.getvalue()),'stock':('stock-any-name.csv',STOCK)})
    assert r.status_code==200,r.text
    assert r.json()['financial_report_available'] and r.json()['items'][0]['item_id']=='P1'
