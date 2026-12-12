# Business Visualization API

## 1. Overview

The visualization API is part of the AI-Powered
Business Analytics & Sales Forecasting Platform.

It provides frontend-ready interactive chart
configurations, business KPI cards and historical
comparison tables.

All financial calculations reuse the existing
historical analytics engine.

The frontend must not independently recalculate
financial metrics.

## 2. Technology Stack

- Python 3.12
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- Decimal-based financial calculations
- Plotly.js-compatible chart configurations

## 3. Start the Backend

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start the server:

```powershell
python -m uvicorn app.main:app --reload
```

Base URL:

http://127.0.0.1:8000

Swagger documentation:

http://127.0.0.1:8000/docs

## 4. Authentication

All visualization endpoints require an authenticated
customer session.

Register using:

POST /auth/register

Login using:

POST /auth/login

Example credentials:

```json
{
  "username": "demo_customer",
  "password": "YourPassword123!"
}
```

The backend manages authentication using session cookies.

Frontend API requests must include credentials:

```javascript
credentials: "include"
```

The frontend origin must be configured as a trusted
origin on the backend.

For example, if the frontend runs on port 5173:

```powershell
$env:TRUSTED_ORIGINS = "http://localhost:5173,http://localhost:8000,http://127.0.0.1:8000"
```

Restart the backend after changing this setting.

Use a consistent hostname for the frontend and backend
during local development, such as localhost.

Do not disable CSRF checks or authentication to resolve
integration problems.

## 5. Visualization Endpoints

### Historical Visualizations

POST /visualization/historical

Optional query parameter:

period=monthly

Returns:

- Historical sales line chart
- Revenue comparison bar chart
- Growth and decline chart
- Cumulative revenue chart

### Performance Visualizations

POST /visualization/performance

Returns:

- Product revenue chart
- Product quantity chart
- Category revenue distribution

### Complete Business Dashboard

POST /visualization/dashboard

Optional query parameter:

period=monthly

Returns:

- All seven chart configurations
- Five business KPI cards
- Historical comparison table
- Data coverage metadata
- Data availability warnings

The dashboard endpoint is recommended when displaying
the complete business analytics dashboard.

## 6. Supported Aggregation Periods

- daily
- weekly
- monthly
- yearly

Default: monthly

Example:

POST /visualization/dashboard?period=monthly

## 7. Request Body

All visualization endpoints accept the existing
SalesDataset schema.

Example:

```json
{
  "currency": "INR",
  "coverage_start": "2025-01-01",
  "coverage_end": "2025-03-31",
  "coverage_complete": true,
  "records": [
    {
      "date": "2025-01-10",
      "revenue": "15000.00",
      "product": "Laptop",
      "category": "Electronics",
      "quantity": 1
    },
    {
      "date": "2025-02-15",
      "revenue": "20000.00",
      "product": "Monitor",
      "category": "Electronics",
      "quantity": 4
    },
    {
      "date": "2025-03-20",
      "revenue": "18000.00",
      "product": "Chair",
      "category": "Furniture",
      "quantity": 6
    }
  ]
}
```

Product, category and quantity information may be
unavailable in some datasets.

Set coverage_complete according to the actual coverage
of the source data.

Do not assume that missing data represents zero sales.

## 8. Dashboard Response

The dashboard response contains:

```json
{
  "currency": "INR",
  "aggregation": "monthly",
  "coverage_start": "2025-01-01",
  "coverage_end": "2025-03-31",
  "coverage_complete": true,
  "charts": {},
  "kpis": {},
  "tables": {},
  "warnings": []
}
```

The empty objects above illustrate the response structure.
Actual API responses contain the generated configurations
and business metrics.

## 9. Chart Identifiers

The charts dictionary contains:

- historical_sales
- revenue_comparison
- growth_decline
- cumulative_revenue
- product_revenue
- product_quantity
- category_distribution

Every chart contains:

- chart_id
- title
- chart_type
- status
- message
- data
- layout
- config

The frontend must use the returned data, layout and config
fields when rendering graphs.

The backend controls graph styling and business logic.

## 10. Frontend API Integration

Example JavaScript implementation:

```javascript
const API_BASE = "http://localhost:8000";

async function login(username, password) {

    const response = await fetch(
        `${API_BASE}/auth/login`,
        {
            method: "POST",
            credentials: "include",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                username,
                password
            })
        }
    );

    if (!response.ok) {
        throw new Error(
            `Login failed: ${response.status}`
        );
    }

    return await response.json();
}


async function getDashboard(
    dataset,
    period = "monthly"
) {

    const response = await fetch(
        `${API_BASE}/visualization/dashboard`
        + `?period=${encodeURIComponent(period)}`,
        {
            method: "POST",
            credentials: "include",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(dataset)
        }
    );

    if (!response.ok) {
        throw new Error(
            `Dashboard request failed: ${response.status}`
        );
    }

    return await response.json();
}
```

## 11. Render Charts with Plotly.js

Install or load Plotly.js through the frontend project.

For an npm-based frontend:

```bash
npm install plotly.js-dist-min
```

Example import:

```javascript
import Plotly from "plotly.js-dist-min";
```

Render any chart using:

```javascript
async function renderChart(container, chart) {

    await Plotly.newPlot(
        container,
        chart.data,
        chart.layout,
        chart.config
    );
}
```

Example:

```javascript
const dashboard = await getDashboard(dataset);

await renderChart(
    document.getElementById("sales-chart"),
    dashboard.charts.historical_sales
);
```

Use Plotly.react when updating an existing graph:

```javascript
await Plotly.react(
    container,
    chart.data,
    chart.layout,
    chart.config
);
```

The frontend does not need to independently configure
individual graph colours, legends, axes or tooltips.

Use a locally bundled Plotly dependency for the actual
application rather than relying on the demo preview CDN.

## 12. Business KPI Cards

The kpis dictionary contains:

- total_revenue
- average_sales
- highest_sales
- lowest_sales
- overall_growth

Each KPI contains:

- kpi_id
- label
- value
- display_value
- unit
- status
- direction
- color
- subtitle
- related_periods

Use display_value when displaying the KPI.

Use color and direction to represent growth, decline
and unavailable information.

Do not independently calculate KPI values from chart
coordinates.

## 13. Historical Comparison Table

Access the table using:

dashboard.tables.historical_comparison

The response contains:

- table_id
- title
- columns
- rows
- status
- message

Use the returned columns to construct table headers.

Use the corresponding row keys to populate cells.

Growth values include display text, direction, colour
and unavailability reasons.

Render business data as text, not raw HTML.

## 14. Data Availability

Possible statuses:

ok:
Metric or chart data is available.

partial:
Some information is incomplete or unavailable.

unavailable:
The metric cannot be calculated or displayed reliably.

The frontend must display relevant messages and warnings.

A null value is not necessarily zero.

Unavailable percentages should display N/A.

## 15. Financial Precision

Financial values used in analytics calculations are
represented using Decimal.

Exact monetary values in KPI cards and table rows are
returned as strings.

Numeric chart coordinates are intended for rendering.

Exact tooltip values are included in customdata.

Do not use floating-point chart coordinates as the
source of authoritative financial totals.

## 16. Chart Styling

Primary revenue: #2563EB

Cumulative revenue: #6366F1

Positive growth: #15803D

Negative growth: #DC2626

Neutral or unavailable: #64748B

Highest revenue: #0F766E

Lowest revenue: #B45309

The backend defines chart-specific styling.

The frontend controls dashboard placement, surrounding
cards, navigation and overall page layout.

## 17. HTTP Status Codes

200: Successful request

401: Missing, invalid or expired authentication

403: Request rejected by origin security checks

422: Invalid request data or aggregation period

500: Unexpected server error

Handle failed requests appropriately in the frontend.

## 18. Security and Data Handling

- Authentication is required.
- Existing session validation is reused.
- Trusted-origin checks protect POST requests.
- Business visualization responses use no-store caching.
- Each dashboard is generated from its request dataset.
- Visualization requests do not persist sales datasets.
- Do not expose credentials or session tokens.
- Do not render untrusted business data as raw HTML.

## 19. Automated Testing

Run visualization tests:

```powershell
python -m pytest tests/test_visualization.py -q
```

Expected at Phase 4 completion:

50 passed

Run the complete backend test suite:

```powershell
python -m pytest -q
```

Expected at Phase 4 completion:

107 passed

## 20. Development Status

Implemented:

- Historical revenue visualization
- Revenue comparisons
- Growth and decline visualization
- Cumulative revenue visualization
- Product revenue and quantity charts
- Category revenue distribution
- Business KPI cards
- Historical comparison tables
- Protected visualization APIs
- Local browser rendering verification

Not included in this phase:

- ML prediction integration
- Future forecasting charts
- PDF and Excel report exports
- File upload and column mapping
- Production frontend development
- Deployment