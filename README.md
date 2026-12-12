# Vyapari Vikryantra

**Clarity today. Confidence tomorrow.**

AI-powered business intelligence and demand forecasting for retailers and small businesses. Vyapari Vikryantra turns historical sales and current inventory data into actionable purchasing decisions, financial projections and downloadable reports.

[Live application](https://vyapari-vikryantra-frontend.vercel.app) · [API documentation](https://vyapari-vikryantra-backend-production.up.railway.app/docs) · [Backend repository](https://github.com/aayushmansingh2008/vyapari-vikryantra-backend) · [Frontend repository](https://github.com/aayushmansingh2008/vyapari-vikryantra-frontend)

## The problem

Small retailers often rely on spreadsheets, historical records and manual estimates to decide what to stock and when to reorder. Understocking can result in missed sales; overstocking can tie up working capital. Sales data alone does not tell a business how much to purchase or what gross profit it could earn.

## Our solution

Vyapari Vikryantra combines descriptive business analytics, probabilistic sales forecasts and inventory planning in a single web application. Businesses can upload historical sales data, optionally add current stock and pricing, and obtain an actionable four-week forecast with product-level purchase recommendations.

## Features

| Feature | Capability |
| --- | --- |
| Authentication | Account registration, login and server-managed sessions |
| Data studio | Historical spreadsheet import, column mapping and validation |
| Historical analytics | Revenue trends, product performance, charts and tables |
| AI forecasting | Amazon Chronos-2-small, weekly forecasts and historical backtesting |
| Sales input formats | Standard CSV/Excel and supported Tally ERP Excel layout |
| Inventory planning | Product-level stock gaps, reorder decisions, order quantities and costs |
| Financial projections | Expected revenue, gross profit, margin and capital in current stock |
| Probabilistic forecasts | 10th, 50th and 90th percentile predictions |
| Business insights | Rule-based insights from historical analytics |
| Custom reports | Optional company name, GSTIN, contact information and address |
| Exports | PDF and Excel reports, historical chart PNG/PDF exports |
| Localized presentation | INR and Indian number formatting |

## Architecture

```mermaid
flowchart TD
    U[Business user] --> F[Vite frontend on Vercel]
    F -->|HTTPS /api proxy| A[FastAPI on Railway]
    A --> DB[(SQLite persistent volume)]
    A --> H[Historical analytics and visualization]
    A --> D[Sales data handler]
    D --> M[Chronos-2-small forecasting]
    M --> S[Stock and financial analysis]
    A --> R[PDF and Excel reporting]
    S --> A
    M --> A
```

The frontend sends authenticated requests through a Vercel rewrite to the FastAPI backend. Sales files are normalized by the data handler before inference; the stock handler combines predicted demand with uploaded inventory and pricing. Forecast results are returned as JSON and can be exported without rerunning inference. The cloud database stores account and session records on a persistent volume.

## Forecasting methodology

- Normalize sales timestamps, item identifiers and quantities; aggregate to weekly time series.
- Select up to five item IDs by historical demand.
- Evaluate the model on a 12-week historical holdout.
- Use the pretrained `autogluon/chronos-2-small` model on CPU to forecast four weekly periods, using quantiles 0.1, 0.5 and 0.9.
- Combine expected demand and the upper quantile with current stock and prices to calculate purchasing recommendations and financial projections.

The existing accuracy metric compares aggregate predicted and actual demand per item across the holdout, then averages the item-level scores. It is not a measure of daily or weekly prediction accuracy and does not guarantee future accuracy.

Inventory target = rounded average of expected demand and the 90th-percentile demand estimate. Units to order = positive target-stock gap, rounded up. Order cost = units to order × unit cost. Expected revenue = expected demand × selling price. Expected gross profit = expected demand × (selling price − unit cost). Overall gross margin = total expected gross profit ÷ expected revenue × 100 (when revenue is positive).

## Demonstration results

The following results were observed using the retail sample and illustrative stock/pricing data:

| Metric | Observed result |
| --- | ---: |
| Historical backtest score | 96.28% |
| Forecast period | 4 weeks |
| Selected item IDs | 5 |
| Expected demand (weekly aggregate) | 20,128 units |
| Items recommended for reorder | 3 |
| Estimated reorder cost | ₹7,55,285 |
| Expected revenue | ₹32,50,470 |
| Expected gross profit | ₹10,49,960 |
| Overall gross profit margin | 32.3% |

These are demonstration results for the selected products, not actual earned revenue or guaranteed outcomes. Independent rounding of item and weekly totals can produce small differences. Gross profit excludes overhead and taxes.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | Vite, JavaScript, HTML, CSS, Plotly, ExcelJS |
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic, SQLAlchemy |
| Machine learning | Chronos-2-small, PyTorch, Pandas, NumPy |
| Reports | ReportLab, openpyxl, Plotly, Kaleido / Chromium |
| Authentication | Argon2 password hashing, HttpOnly session cookies, rate limiting |
| Database | SQLite with persistent cloud storage |
| Hosting | Vercel (frontend), Railway (backend + ML) |
| Version control | Git and GitHub |

## Run locally

Prerequisites: Python 3.12, Node.js 22 LTS (or another compatible release), Git and Chrome/Chromium for historical chart image exports. Internet access is needed for the initial pretrained model download. Run these commands in Windows PowerShell, after obtaining access to both repositories.

### Backend — terminal 1

```powershell
git clone https://github.com/aayushmansingh2008/vyapari-vikryantra-backend.git
cd vyapari-vikryantra-backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-ml.txt python-multipart
$env:TRUSTED_ORIGINS = 'http://127.0.0.1:8000,http://127.0.0.1:5173'
$env:COOKIE_SECURE = 'false'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API documentation: <http://127.0.0.1:8000/docs>

### Frontend — terminal 2

```powershell
git clone https://github.com/aayushmansingh2008/vyapari-vikryantra-frontend.git
cd vyapari-vikryantra-frontend
npm.cmd ci
$env:VITE_API_URL = 'http://127.0.0.1:8000'
npm.cmd run dev
```

Application: <http://127.0.0.1:5173>. Use the same host (`127.0.0.1`) for both services. The local insecure-cookie setting is only for HTTP development; use secure cookies in production.

## Quick demo

1. Open the live application and create a test account.
2. Use **Overview → Try sample data** to explore historical analytics.
3. Navigate to **AI forecasting** and select **Standard** or **Tally**.
4. Upload an appropriate historical sales file. For financial analysis, upload a separate stock/pricing file with matching item IDs.
5. Optionally enter company details and generate the forecast.
6. Review weekly demand, stock decisions, backtest results and financial metrics.
7. Download the PDF and Excel forecast reports.

The local development sample files are `retail_store_inventory.csv` and `stock_demo.csv` under `ml_samples/`. They were intentionally excluded from the GitHub upload; obtain the team-approved demo dataset separately, or use the application's templates with your own data. The Tally sample `DayBook.xlsx` is in the original development archive. Use sales-only mode for Tally unless you have a corresponding stock file.

### Example standard input

```csv
Date,Store ID,Product ID,Units Sold
2025-01-01,S001,P0001,25
2025-01-02,S001,P0001,30
```

The above is a format illustration only, not a runnable forecasting dataset. Supply at least 13 weekly periods and sufficient historical data. The stock file should use the normalized item ID (including the store prefix when present):

```csv
Product ID,Current Stock,Cost Price,Sale Price
S001_P0001,250,100,150
```

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Create authenticated session |
| GET | `/auth/me` | Current account |
| POST | `/auth/logout` | End session |
| POST | `/visualization/dashboard` | Historical charts, KPIs and tables |
| POST | `/analytics/report` | Historical analytics |
| POST | `/forecast/run` | Authenticated multipart sales/stock forecasting |
| POST | `/forecast/export/pdf` | Export forecast JSON to PDF |
| POST | `/forecast/export/excel` | Export forecast JSON to Excel |
| POST | `/reports/pdf` | Historical PDF report |
| POST | `/reports/excel` | Historical Excel report |
| POST | `/reports/chart/png` | Historical chart PNG |
| POST | `/reports/chart/pdf` | Historical chart PDF |
| GET | `/health` | Health check |

Forecast upload fields: `sales`, `source_type` (`standard` or `tally`), optional `stock`, `company_name`, `gstin`, `contact_number`, `email` and `address`. Each uploaded forecast file is limited to 15 MiB by the backend. Refer to live Swagger for the complete schema.

## Tests

```powershell
# Backend repository (activated virtual environment)
python -m pytest -q

# Frontend repository
npm.cmd test
npm.cmd run build
```

Milestones confirmed during development: 159 backend tests passed before the final feature update, the frontend production build succeeded, and all six reported live integration checks passed (login, backend connectivity, forecast, stock/finance, PDF and Excel). The latest complete regression-test count has not been independently reconfirmed.

## Deployment

The backend repository includes a Dockerfile with CPU PyTorch and Chromium. Railway runs FastAPI on its assigned `PORT`. Attach a volume at `/data`, set `DATABASE_URL=sqlite:////data/business_analytics.db`, set `COOKIE_SECURE=true` and configure `TRUSTED_ORIGINS` with the exact approved HTTPS domains. On Vercel, use the Vite preset, `npm run build`, output `dist`, and `VITE_API_URL=/api` with the repository's `vercel.json` rewrite. Do not commit secrets, private datasets or database files.

## Scope and limitations

- Forecasts cover four weeks (28 days) after the supplied data's last forecastable period, not necessarily today's date.
- The current model selects up to five item IDs; totals are for these selected series rather than the entire catalogue.
- Stock and financial results require matching stock/pricing data; they are not fabricated when those inputs are absent.
- GSTIN checking validates format, not registration with government authorities.
- Forecast accuracy varies with data quality, demand patterns and forecast horizon. Financial results are estimates.
- Forecast exports use client-supplied forecast JSON and are not independently authenticated financial records.
- Uploaded forecast files are temporary and workspace data is in-memory; this prototype is not a permanent ERP or accounting system.
- Railway trial credits and memory limits may restrict uptime or concurrent inference. Availability is not guaranteed after the trial expires.

## Future scope

Full-catalogue forecasts, configurable horizons, more ERP formats, persistent business datasets, supplier lead times, deeper forecast evaluation and enterprise reporting.

---

Built as a hackathon project to make business analytics and inventory planning more accessible to small businesses.
