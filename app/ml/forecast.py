"""Original weekly Chronos-2 workflow, with runtime fixes and callable entry point."""
import argparse
import json
import numpy as np
import pandas as pd
from .datahandler import prepare_forecast_data
from .stockhandler import load_stock_and_pricing, build_financial_report


def run_forecast(sales_file, stock_file=None, source_type="standard", user_meta=None, pipeline=None):
    #loading the file name:
    file_name = sales_file
    model_input, _,  covariates = prepare_forecast_data(
    file_path = file_name,
    source_type=source_type,
    freq="W",
    top_n_item=5
    )

    #the train test split 
    test_weeks =12
    all_weeks = sorted(pd.Timestamp(x) for x in model_input["timestamp"].unique())
    if len(all_weeks) <= test_weeks:
        raise ValueError("At least 13 weekly periods are required for the original 12-week backtest")
    cutoff_date = all_weeks[-(test_weeks+1)]

    train_df = model_input[model_input["timestamp"]<=cutoff_date].copy()
    test_df = model_input[model_input["timestamp"]> cutoff_date].copy()
    print(f"Training upto :{cutoff_date.date()}")

    if pipeline is None:
        from chronos import Chronos2Pipeline
        pipeline = Chronos2Pipeline.from_pretrained("autogluon/chronos-2-small", device_map="cpu")

    chronos_preds = pipeline.predict_df(
        train_df[["timestamp","item_id", "target"]],
        prediction_length=test_weeks,
        quantile_levels=[0.1,0.5,0.9],
        id_column="item_id",
        timestamp_column="timestamp",
        target="target",
        )

    chronos_summary = chronos_preds.groupby("item_id", as_index=False)["predictions"].sum().rename(
        columns={"predictions":"Chronos_Pred"})
     #printing all the summary
    actual_summary = test_df.groupby("item_id", as_index=False)["target"].sum().rename(
        columns={"target":"Actual_Sales"})
    results = actual_summary.merge(chronos_summary, on="item_id").round(0)

    #calculate accuracy
    results["accuracy_%"] = (
        100 - (abs(results["Chronos_Pred"]-results["Actual_Sales"])/results["Actual_Sales"].replace(0,np.nan)*100).clip(lower=0).round(1))
    print("\n===CHRONOS-2 12-WEEK HOULDOUT BACKTEST===")
    print(results.to_string(index=False)),
    print(f"\nOverall Chronos-2 Accuracy: {results['accuracy_%'].mean():.1f}%")


    live_forecast = pipeline.predict_df(
        model_input[["timestamp", "item_id", "target"]],
        prediction_length=4,
        quantile_levels=[0.1,0.5,0.9],
        id_column="item_id",
        timestamp_column="timestamp",
        target="target"
        )

    reorder_plan = live_forecast.groupby("item_id", as_index=False).agg(
        Expected_4Wk_Demand=("predictions","sum"),
        Safe_stock90pct=("0.9","sum")).round(0)

    print("\n NEXT 4 WEEKS INVENTORY REORDER PLAN")
    print(reorder_plan.to_string(index=False))


    ###chronos model is run with 95.7% accuracy###


    #store performance entire

    store_forecast = (
        live_forecast.groupby("timestamp")
        .agg(
            store_expected_sales=("predictions","sum"),
            store_safety_stock = ("0.9","sum")).reset_index())
    store_forecast[["store_expected_sales","store_safety_stock"]] = (
        store_forecast[["store_expected_sales", "store_safety_stock"]].round(0))

    print("\n=== entire store [redicted forecase and expected performance (next 4 weeks)===")
    print(store_forecast.to_string(index=False))
    print("Total Store Expected Unites:", store_forecast["store_expected_sales"].sum())


    selected_item = model_input["item_id"].unique()[0]

    product_forecast =(
        live_forecast[live_forecast["item_id"] ==selected_item][["timestamp","0.1", "predictions", "0.9"]]  
        .rename(columns={
            "timestamp": "Week",
            "0.1":"Min_Expected",
           "predictions":"Expected_Sales",
           "0.9":"Safety_Stock"}))
    product_forecast[["Min_Expected", "Expected_Sales", "Safety_Stock"]] = (
        product_forecast[["Min_Expected", "Expected_Sales", "Safety_Stock"]].round(0)
        )


    print(f"\n=== Product Forecast for Item: {selected_item} (next 4 weeks) ===")
    print(product_forecast.to_string(index=False))


    ## to give more predicition using the sales nummbr helping one to undertand how much would everything cost

    FREQ = "W"
    FORECAST_WEEKS = 4
    USER_META = user_meta or {}

    forecast_for_finance = reorder_plan.rename(
        columns = {
            "Expected_4Wk_Demand" : "expected_demand",
            "Safe_stock90pct" : "safe_stock_90pct"
        }
    )
    financial_df = None
    kpi_summary = None
    if stock_file is not None:
        stock_df = load_stock_and_pricing(stock_file)
        financial_df, kpi_summary = build_financial_report(forecast_for_finance, stock_df)


        print ("\n === INVENTORY REORDER &AND FINANCIA REPORT")
        finance_cols = [
            "item_id", "current_stock", "cost_price", "sale_price",
            "stock_value", "target_stock", "status", "units_to_order",
            "surplus_units", "order_cost", "expected_revenue",
            "expected_profit", "profit_margin_pct"
            ]
        print(financial_df[finance_cols].to_string(index=False))
        print("\n=== STORE WIDE FINANCIAL SUMMARY===")
        for k, v in kpi_summary.items():
            print(f"{k}:{v}")
        if financial_df.empty:
            raise ValueError("No matching sales and stock item IDs")
    else:
        print("Stock file not supplied: financial report skipped; sales forecasts still available.")

    #covenrts timestamps to iso strings aso json.dump never fails

    store_series = store_forecast.copy()
    store_series["timestamp"] = store_series["timestamp"].astype(str)

    product_series = product_forecast.copy()
    product_series["Week"] = product_series["Week"].astype(str)

    dashboard_output = {
        "user": USER_META,
        "config": {
            "freq": FREQ,
            "forecast_weeks": FORECAST_WEEKS,
            "backtest_accuracy_pct": round(float(results["accuracy_%"].mean()), 2),
            "selected_item": str(selected_item),
        },
        "kpis": kpi_summary,
        "items": financial_df.to_dict(orient="records") if financial_df is not None else None,
        "reorder_plan": reorder_plan.to_dict(orient="records"),
        "backtest": results.to_dict(orient="records"),
        "financial_report_available": financial_df is not None,
        "store_weekly_forecast": store_series.to_dict(orient="records"),
        "product_weekly_forecast": product_series.to_dict(orient="records"),
    }

    # Convert pandas/NumPy scalar values and non-finite results to valid JSON.
    return json.loads(pd.Series(dashboard_output).to_json(date_format="iso"))


def main():
    parser = argparse.ArgumentParser(description="Run the original weekly Chronos-2 forecast")
    parser.add_argument("--sales", required=True)
    parser.add_argument("--stock")
    parser.add_argument("--source", choices=["standard", "tally"], default="standard")
    parser.add_argument("--output", default="dashboard_report.json")
    args = parser.parse_args()
    report = run_forecast(args.sales, args.stock, args.source)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(f"Saved report to {args.output}")


if __name__ == "__main__":
    main()
