import os
import pandas as pd
import numpy as np
import re
def clean_numeric(series:pd.Series) -> pd.Series:
    #strip currencies ,symbols, commas etex
    cleaned= (
        series.astype(str)
        .str.replace(r"[$₹]" ,"", regex=True)
        .str.replace(r"(?i)\b(rs\.?|inr|pcs|usd|nos|units|mtr|kgs|fts|ft|feet|foot|kilogram|litre|ltr|pices|kgs|)\b", "",regex=True)
        .str.replace(",", "", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors ="coerce")
    #Reads csv or excle or other file and locates the true header row wothin top scanned rows

def read_stock_table(file_path:str, scan_rows: int= 60)-> pd.DataFrame:
    ext=os.path.splitext(file_path)[1].lower()
    if ext ==".csv":
        raw = pd.read_csv(file_path, header = None, low_memory=False)
    elif ext in [".xlsx",".xls"]:
        raw= pd.read_excel(file_path, header = None)
    else:
        raise ValueError(f"Unsupported file type : {ext}")

    keywords ={
        "item", "product", "sku", "store", "branch",
        "stock", "inventory", "qty", "quantity", "on hand", "closing",
        "cost", "purchase", "buy", "cp", "sale", "selling", "mrp", "price", "sp", "rate"
    }
    best_row, best_score =0 , -1
    for idx in range(min(scan_rows,len(raw))):
        vals = [str(v).strip().lower() for v in raw.iloc[idx].dropna()]
        if len(vals) <2:
                        continue
        score =sum(3 for v in vals if any (k in v for k in keywords)) + len(vals)

        if score > best_score:
            best_score, best_row = score, idx
    headers = raw.iloc[best_row].fillna("").astype(str).str.strip().tolist()
    df = raw.iloc[best_row + 1:].copy().reset_index(drop = True)
    df.columns = [h if h else f"Col_{i}" for i , h in enumerate(headers)]
    return df



### extract cost price sale price and stadnrdize 
def load_stock_and_pricing(file_path:str) ->pd.DataFrame:
    df = read_stock_table(file_path)
    col_map = {c: c.lower() for c in df.columns}

    def match_col(candidates):
        for cand in candidates:
            for orig, low in col_map.items():
                if cand == low or cand in low:
                    return orig
        return None

    item_col = match_col(["product id", "item id", "sku", "item code", "particulars", "product", "item"])
    store_col = match_col(["store_id", "store id", "store", "branch", "outlet", "warehouse"])
    stock_col = match_col(["current_stock", "current stock", "closing stock", "inventory level", "stock", "on hand", "qty", "quantity"])
    cost_col = match_col(["cost_price", "cost price", "purchase price", "buying price", "unit cost", "cp", "cost"])
    sale_col = match_col(["sale_price", "sale price", "selling price", "retail price", "mrp", "sp", "price", "rate"])

    missing = [name for name, col in [
        ("item_id", item_col),("current_stock", stock_col),
        ("cost_price", cost_col),("sale_price", sale_col)
        ] if col is None]
    if missing: 
        raise ValueError(f"Missing required colmns {missing}. Found headers : {list(df.columns)}")
    if store_col:
        df["item_id"] = (
            df[store_col].astype(str).str.strip().str.upper()
            + "_"
            + df[item_col].astype(str).str.strip().str.upper())
    else:
        df["item_id"] = df[item_col].astype(str).str.strip().str.upper()

    out = pd.DataFrame({
        "item_id" : df["item_id"],
        "current_stock": clean_numeric(df[stock_col]),
        "cost_price" : clean_numeric(df[cost_col]),
        "sale_price": clean_numeric(df[sale_col]),
        }).dropna(subset=["item_id", "current_stock", "cost_price", "sale_price"])

    out = out.groupby("item_id", as_index=False).agg({
        "current_stock" : "sum",
        "cost_price" : "mean",
        "sale_price":"mean"})

    out["stock_value"] = (out["current_stock"]* out["cost_price"]).round(2)
    return out



def build_financial_report(forecast_summary: pd.DataFrame, stock_df: pd.DataFrame):

    df = forecast_summary.merge(stock_df, on = "item_id", how="inner").copy()

    df["target_stock"] = ((df["expected_demand"]+ df["safe_stock_90pct"])/2).round(0)


    df["stock_gap"] = df["target_stock"] - df["current_stock"]


    df["status"] = np.where(df["stock_gap"]>0, "REORDER NOW", "DO NOT REORDER")
    df["units_to_order"] = np.where(df["stock_gap"]>0 , np.ceil(df["stock_gap"]), 0).astype(int)
    df["surplus_units"] = np.where(df["stock_gap"]<0, np.floor(df["stock_gap"].abs()), 0).astype(int)


    df["order_cost"] = (df["units_to_order"]*df["cost_price"]).round(2)
    df["expected_revenue"] = (df["expected_demand"]*df["sale_price"]).round(2)
    df["expected_profit"] = (df["expected_demand"]*(df["sale_price"] - df["cost_price"])).round(2)
    df["profit_margin_pct"] = np.where(
        df["expected_revenue"]> 0,
        ((df["expected_profit"]/df["expected_revenue"])*100).round(2), 0.0)


    kpi_summary ={
        "total_capital_in_stock":round(df["stock_value"].sum(), 2),
        "total_reorder_cost":round(df["order_cost"].sum(),2),
        "total_expected_revenue": round(df["expected_revenue"].sum(), 2),
        "total_expected_profit": round(df["expected_profit"].sum(), 2),
        "items_to_reorder": int((df["status"] == "REORDER NOW").sum()),
        "items_overstocked": int((df["status"] == "DO NOT REORDER").sum()),
        }

    ###isshin ashina

    return df.sort_values("order_cost", ascending=False).reset_index(drop=True), kpi_summary









    




