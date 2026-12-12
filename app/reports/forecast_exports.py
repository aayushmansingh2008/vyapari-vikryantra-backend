"""Render existing Chronos output. No inference or forecast calculations here."""
from io import BytesIO
from math import isfinite
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from app.number_format import indian_number
from app.ml.integration import company_metadata
from app.reports.pdf import create_styles, create_table, safe_text
from app.reports.excel import write_cell


class ForecastExport(BaseModel):
    """Accept the JSON returned by /forecast/run, unchanged."""
    model_config = ConfigDict(extra='forbid')
    user: dict[str, Any] = Field(default_factory=dict)
    config: dict[str, Any]
    kpis: dict[str, Any] | None
    items: list[dict[str, Any]] | None = Field(max_length=5)
    reorder_plan: list[dict[str, Any]] = Field(min_length=1, max_length=5)
    backtest: list[dict[str, Any]] = Field(min_length=1, max_length=5)
    financial_report_available: bool
    store_weekly_forecast: list[dict[str, Any]] = Field(min_length=4, max_length=4)
    product_weekly_forecast: list[dict[str, Any]] = Field(min_length=4, max_length=4)


# key, column label, presentation type (t=text, u=units, n=amount, p=percentage)
STORE = [('timestamp','Week','t'), ('store_expected_sales','Expected units','u'), ('store_safety_stock','Safety stock (units)','u')]
PRODUCT = [('Week','Week','t'), ('Min_Expected','Minimum units','u'), ('Expected_Sales','Expected units','u'), ('Safety_Stock','Safety stock (units)','u')]
REORDER = [('item_id','Item ID','t'), ('Expected_4Wk_Demand','Expected units','u'), ('Safe_stock90pct','90th percentile units','u')]
BACKTEST = [('item_id','Item ID','t'), ('Actual_Sales','Actual units','u'), ('Chronos_Pred','Predicted units','u'), ('accuracy_%','Accuracy (%)','p')]
INVENTORY = [('item_id','Item ID','t'), ('current_stock','Current stock','u'), ('target_stock','Target stock','u'), ('units_to_order','Order units','u'), ('surplus_units','Surplus units','u'), ('status','Status','t')]
FINANCE = [('item_id','Item ID','t'), ('cost_price','Cost price','n'), ('sale_price','Sale price','n'), ('stock_value','Stock value','n'), ('order_cost','Order cost','n'), ('expected_revenue','Expected revenue','n'), ('expected_profit','Expected profit','n'), ('profit_margin_pct','Margin (%)','p')]
KPIS = [('total_capital_in_stock','Capital in stock','n'), ('total_reorder_cost','Reorder cost','n'), ('total_expected_revenue','Expected revenue','n'), ('total_expected_profit','Expected profit','n'), ('items_to_reorder','Items to reorder','u'), ('items_overstocked','Items overstocked (model label)','u')]


def checked(value, kind):
    if kind == 't':
        if not isinstance(value, str) or not value.strip() or len(value) > 150:
            raise ValueError('Invalid text in forecast')
    elif value is not None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or abs(value) >= 10**15:
            raise ValueError('Invalid numeric value in forecast')
    return value


def data_rows(records, columns):
    try:
        return [[checked(record[key], kind) for key, _, kind in columns] for record in records]
    except KeyError as exc:
        raise ValueError('Missing forecast field') from exc


def sections(report):
    cfg = report.config
    if cfg.get('freq') != 'W' or cfg.get('forecast_weeks') != 4:
        raise ValueError('Unexpected forecasting configuration')
    item = checked(cfg.get('selected_item'), 't')
    if 'backtest_accuracy_pct' not in cfg:
        raise ValueError('Missing accuracy')
    accuracy = checked(cfg['backtest_accuracy_pct'], 'p')
    available = report.financial_report_available
    if available != bool(report.items and report.kpis) or (not available and (report.items is not None or report.kpis is not None)):
        raise ValueError('Inconsistent financial report')
    # Currency is not specified by the source engine; retain its input monetary units.
    summary = [('Model','Chronos-2-small','t'), ('Scope','Up to 5 selected items','t'), ('Forecast horizon (weeks)',4,'u'), ('Backtest horizon (weeks)',12,'u'), ('Backtest accuracy (%)',accuracy,'p'), ('Selected item',item,'t'), ('Financial report','Available' if available else 'Not available (stock/pricing file missing)','t')]
    if available:
        if 'overall_profit_margin_pct' in report.kpis:
            summary.append(('Overall profit margin (%)', checked(report.kpis['overall_profit_margin_pct'], 'p'), 'p'))
        for key, label, kind in KPIS:
            if key not in report.kpis:
                raise ValueError('Missing financial KPI')
            summary.append((label, checked(report.kpis[key], kind), kind))
    tables = [('Weekly demand',STORE,report.store_weekly_forecast), ('Selected item forecast',PRODUCT,report.product_weekly_forecast), ('Reorder plan',REORDER,report.reorder_plan), ('Backtest',BACKTEST,report.backtest)]
    if available:
        tables.extend([('Inventory details',INVENTORY,report.items), ('Financial details',FINANCE,report.items)])
    return summary, [(name, cols, data_rows(records, cols)) for name, cols, records in tables]


def display(value, kind):
    if value is None:
        return 'N/A'
    if kind == 't':
        return value
    return indian_number(value, 0 if kind == 'u' and value == int(value) else 2) + ('%' if kind == 'p' else '')


def generate_forecast_pdf(report, username):
    summary, tables = sections(report)
    buf = BytesIO()
    styles = create_styles()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=40, bottomMargin=40, title='ML Forecast Report')
    story = [Paragraph('ML Forecast Report', styles['ReportTitle']), Paragraph('Customer: ' + safe_text(username), styles['ReportBody']), Paragraph('Source: supplied forecast response. Forecasts are estimates, not guaranteed outcomes. Financial amounts use the source dataset currency; demand is in units.', styles['ReportBody']), Spacer(1,8), create_table(['Metric','Value'], [[label, display(value, kind)] for label,value,kind in summary],styles)]
    meta = company_metadata(report.user)
    if meta:
        labels = {'gstin':'GSTIN', 'contact_number':'Contact', 'email':'Email', 'address':'Address'}
        header = []
        if 'company_name' in meta:
            header.append(Paragraph(safe_text(meta['company_name']), styles['ReportTitle']))
        for key, label in labels.items():
            if key in meta:
                header.append(Paragraph(label + ': ' + safe_text(meta[key]), styles['ReportBody']))
        header.append(Spacer(1, 10))
        story = header + story
    for name, cols, rows in tables:
        story.append(Paragraph(name, styles['ReportHeading']))
        story.append(create_table([label for _,label,_ in cols], [[display(value, col[2]) for value,col in zip(row,cols)] for row in rows], styles))
    doc.build(story)
    return buf.getvalue()


def generate_forecast_excel(report, username):
    summary, tables = sections(report)
    wb = Workbook()
    wb.remove(wb.active)
    def sheet(name, headers, rows):
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        for i, header in enumerate(headers,1):
            c = write_cell(ws,1,i,header)
            c.font = Font(bold=True,color='FFFFFF')
            c.fill = PatternFill('solid',fgColor='142B49')
            c.alignment = Alignment(wrap_text=True,vertical='center')
            ws.column_dimensions[get_column_letter(i)].width = max(18,min(38,len(header)+6))
        ws.row_dimensions[1].height = 30
        for r, row in enumerate(rows,2):
            for c,(value,kind) in enumerate(row,1):
                fmt = None
                if kind != 't' and value is not None:
                    fmt = '[$-en-IN]#,##,##0' if kind == 'u' and value == int(value) else '[$-en-IN]#,##,##0.00'
                    if kind == 'p': fmt += '"%"'
                cell = write_cell(ws,r,c,value,fmt)
                if isinstance(value,str):
                    ws.column_dimensions[get_column_letter(c)].width = max(ws.column_dimensions[get_column_letter(c)].width,min(65,len(value)+3))
                if r % 2 == 0: cell.fill = PatternFill('solid',fgColor='F1F5F9')
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions
    meta = company_metadata(report.user)
    company_labels = {'company_name':'Company', 'gstin':'GSTIN', 'contact_number':'Contact', 'email':'Email', 'address':'Address'}
    summary = [(company_labels[key], value, 't') for key, value in meta.items()] + [('Customer',username,'t'),('Source','Supplied forecast response','t'),('Currency','Monetary units from source dataset','t')] + summary
    sheet('Summary',['Metric','Value'], [[(label,'t'),(value,kind)] for label,value,kind in summary])
    for name, cols, rows in tables:
        sheet(name,[label for _,label,_ in cols], [list(zip(row,[col[2] for col in cols])) for row in rows])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
