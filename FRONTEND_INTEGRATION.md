# Business Analytics API — Frontend Integration

## Setup

Run `python -m uvicorn app.main:app --reload` from the backend root. Swagger: http://127.0.0.1:8000/docs. Use the same hostname consistently. For a separate local frontend, set `TRUSTED_ORIGINS` before starting the backend, e.g. in PowerShell:

```powershell
$env:TRUSTED_ORIGINS = 'http://127.0.0.1:8000,http://127.0.0.1:5173'
python -m uvicorn app.main:app --reload
```

Use the actual frontend origin/port. For production use HTTPS, `COOKIE_SECURE=true`, and preferably serve frontend and API on the same site. The session cookie is HttpOnly and SameSite=Lax; cross-site deployments need additional design. Never store passwords or session tokens in frontend storage.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /auth/register | Create account |
| POST | /auth/login | Establish session |
| GET | /auth/me | Current account |
| POST | /auth/logout | End session |
| POST | /analytics/summary | Sales summary |
| POST | /analytics/trends | Trends |
| POST | /analytics/products | Product/category analytics |
| POST | /analytics/report | Combined analytics |
| POST | /reports/pdf | PDF report |
| POST | /reports/excel | XLSX report |
| POST | /reports/chart/png | PNG chart |
| POST | /reports/chart/pdf | PDF chart |

Consult Swagger for analytics and visualization request schemas. Report endpoints require a valid session cookie and trusted origin.

## Example report payload

```json
{
  "dataset": {
    "currency": "INR",
    "coverage_start": "2026-01-01",
    "coverage_end": "2026-03-31",
    "coverage_complete": true,
    "records": [
      {"date":"2026-01-15","revenue":"130000.00","product":"Laptop","category":"Electronics","quantity":2},
      {"date":"2026-02-15","revenue":"170000.00","product":"Laptop","category":"Electronics","quantity":3},
      {"date":"2026-03-15","revenue":"180000.00","product":"Furniture","category":"Office","quantity":5}
    ]
  },
  "options": {"title":"Quarterly Business Report","business_name":"Demo Business","period":"monthly"}
}
```

Send monetary amounts as decimal strings, not JavaScript floating-point values. Coverage completeness must reflect the actual source data. Optional options: `start_date`, `end_date`, `sections`, `charts`. Periods: daily, weekly, monthly, yearly. Sections: summary, historical, growth, products, categories. Chart IDs: historical_sales, revenue_comparison, growth_decline, cumulative_revenue, product_revenue, product_quantity, category_distribution. By default all sections and all charts except product_quantity are selected. An empty charts array disables charts. Excel charts depend on the corresponding worksheet being selected. For individual chart exports add `chart_id` at the root of the same payload.

## JavaScript integration

```javascript
const API = 'http://127.0.0.1:8000';
async function post(path, payload) {
  const response = await fetch(`${API}${path}`, {
    method: 'POST', credentials: 'include',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === 'string' ? error.detail : `Request failed (${response.status})`);
  }
  return response;
}
async function login(username, password) {
  return (await post('/auth/login', {username, password})).json();
}
async function downloadReport(path, payload, fallbackFilename) {
  const response = await post(path, payload);
  const filename = response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1] || fallbackFilename;
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
// Call after login, from the appropriate download button:
// await downloadReport('/reports/pdf', payload, 'report.pdf');
// await downloadReport('/reports/excel', payload, 'report.xlsx');
// await downloadReport('/reports/chart/png', {...payload, chart_id:'historical_sales'}, 'chart.png');
// await downloadReport('/reports/chart/pdf', {...payload, chart_id:'historical_sales'}, 'chart.pdf');
```

Disable the download button while waiting and show errors. Do not parse successful file responses as JSON.

## Limits and errors

- 401: missing/expired session; log in again.
- 403: untrusted origin; check backend configuration.
- 413: request or generated file too large, or PDF group limit exceeded.
- 422: invalid payload, unavailable chart or unsupported numeric precision.
- 429: rate limited (authentication).
- 503: export capacity busy; retry after the indicated delay.
- 500: generation failed; contact backend developer.

Limits: 50,000 records, 3,660 selected days, 16 MiB report request, 25 MiB generated file, 2 concurrent exports per server process, 2,000 groups per selected PDF group section. Chrome is required for Kaleido chart rendering. Excel has 15 significant digits of numeric precision; oversized values are rejected rather than silently rounded by the export writer.

## ML integration status

The prediction export module contains reusable forecast table, PDF section, Excel worksheet and Plotly chart builders. There is no live prediction endpoint or model integration yet. Do not display mock forecasts as real results. Phase 5 will finalize the ML contract and wire these components into downloads.
