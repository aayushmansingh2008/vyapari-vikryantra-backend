import os
import pandas as pd

#to create a universal data handling syste, for both tally and other data setas

def parse_tally_erp(file_path:str):
    with pd.ExcelFile(file_path) as excel_file:
        #prefer sales register if present or choose the largest sheet in the excel file
        target_sheet = (
            "Sales Register"
            if "Sales Register" in excel_file.sheet_names
            else max(excel_file.sheet_names, key = lambda s: len(excel_file.parse(s, header=None, nrows=500)))
            )
    
        raw = excel_file.parse(target_sheet, header = None)


#we check for the first column containing date
    start_row = 0
    for idx in range(min(100,len(raw))):
        parsed_date = pd.to_datetime(raw.iloc[idx, 0], errors ="coerce")
        if pd.notna(parsed_date):
            start_row = idx
            break

    df= raw.iloc[start_row:].copy().reset_index(drop=True)

    #assign standard tally sales register column up to availablecolumns
    tally_cols = ["Date", "Particulars", "Quantity", "Rate","Vch_No", "Debit","Credit"]
    df.columns = tally_cols[: len(df.columns)] + [f"Extra_{i}" for i in range(len(tally_cols), len(df.columns))]


    df["Date"] = pd.to_datetime(df["Date"], errors= "coerce").ffill()
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors= "coerce")
    df["Rate"] = pd.to_numeric(df["Rate"], errors="coerce")


    #forward fill dates and filter out gst details or headers
    clean= df.dropna(subset =["Date", "Particulars", "Quantity"])
    clean = clean[clean["Quantity"]>0]

    clean = clean.rename(columns={"Date": "timestamp", "Particulars":"item_id", "Quantity":"target"})
    clean["item_id"] = clean["item_id"].astype(str).str.strip().str.upper()

    return clean[["timestamp", "item_id","target"]]



def parse_standard_dataset(file_path:str):
    ext= os.path.splitext(file_path)[1].lower()
    if ext == ".csv":
        raw = pd.read_csv(file_path, header = None, low_memory=False)
    elif ext in[".xlsx", ".xls"]:
        raw = pd.read_excel(file_path, header = None)
    else:
        raise ValueError(f"Unsupported file type:{ext}")

    # trying to find the most suitable keywords in the headers 
    #creating a set of most common and usual keywords that might be present
    keywords = {"date", "timestamp", "item", "product", "sku", "unit", "sales", "qty", "quantity","store"}
    best_row , best_score = 0, -1
    for idx in range(min(20, len(raw))):
        vals = [str(v).strip().lower() for v in raw.iloc[idx].dropna()]
        score = sum(2 for v in vals if any(k in v for k in keywords)) + len(vals)
        if score > best_score:
            best_score , best_row = score , idx


    headers = raw.iloc[best_row].fillna("").astype(str).str.strip().tolist()
    df = raw.iloc[best_row +1:].copy().reset_index(drop = True)
    df.columns = [h if h else f"Col_{i}" for i, h in enumerate(headers)]
    
    col_map = {c : c.lower() for c in df.columns}

    def match_col(candidates):
        for cand in candidates:
            for orig, low in col_map.items():
                if cand ==low or cand in low:
                    return orig
        return None

    date_col = match_col(["timestamp", "date", "invoice date"])
    item_col = match_col(["product id", "sku", "item id","item", "product", ])
    target_col = match_col(["units sold", "sales", "quantity", "qty", "demand", "pices"])
    store_col = match_col(["store_id", "store", "branch"])

    missing = [name for name, col in [("date", date_col), ("item", item_col), ("target", target_col)] if col is None]
    if missing:
        raise ValueError(f"Missing sales columns: {missing}. Found: {list(df.columns)}")
    df[date_col] = pd.to_datetime(df[date_col], errors= "coerce")
    df[target_col]= pd.to_numeric(df[target_col], errors = "coerce")
    df = df.dropna(subset=[date_col, item_col, target_col]).copy()
    df = df[df[target_col]>=0]
    
    #but what if there are multiple stores for a business; each store might have different data for the same product hence would make the prediction less accurate
    if store_col:
        df["item_id"] = (
            df[store_col].astype(str).str.strip().str.upper()
            + "_"
            + df[item_col].astype(str).str.strip().str.upper()
        )
    else:
        df["item_id"] = df[item_col].astype(str).str.strip().str.upper()
        
    df = df.rename(columns = {date_col : "timestamp", target_col: "target"})


    # leakage terms
    leakage_term = ["demand forecast" , "units ordered" , "predicted"]
    excluded = { "timestamp", "item_id", "target", store_col , item_col}

    covariates = [
        c for c in df.columns
        if c not in excluded and not any (lt in c.lower()for lt in leakage_term)
    ]
    return df[["timestamp", "item_id", "target"] + covariates].reset_index(drop = True), covariates 
    


def prepare_forecast_data(
    file_path : str,
    top_n_item : int, 
    source_type : str = "tally",
    freq: str = "W"):
    
   

    if source_type.lower() == "tally":
        df = parse_tally_erp(file_path)
        covariates = []
    elif source_type.lower() == "standard":
        df, covariates = parse_standard_dataset(file_path)
    else:
        raise ValueError("source_type must be tally or standard")

    if df.empty:
        raise ValueError("No valid sales rows found")

    # filtering for the top item 
    if top_n_item is not None:
        top_n_item = df.groupby("item_id")["target"].sum().nlargest(top_n_item).index
        df = df[df["item_id"].isin(top_n_item)].copy()


    #resample to user selected frequency of dates or week (sekiro)
    end_date = df["timestamp"].max()
    resampled_grps=[]

    for item , group in df.groupby("item_id"):
        g =group.set_index("timestamp").sort_index()
        agg_dict = {"target":"sum"}
        for cov in covariates:
            if pd.api.types.is_numeric_dtype(g[cov]):
                agg_dict[cov] = "mean"
            else:
                agg_dict[cov] = lambda x:x.mode().iloc[0] if not x.mode().empty else"UNKOWN"

        resampled = g.resample(freq).agg(agg_dict)
        full_idx = pd.date_range(start=resampled.index.min(), end=end_date, freq=freq)
        resampled = resampled.reindex(full_idx)
        resampled["target"] = resampled["target"].fillna(0)


        for cov in covariates:
            resampled[cov] = resampled[cov].ffill().bfill()

        resampled = resampled.reset_index().rename(columns={"index": "timestamp"})
        resampled["item_id"] = item
        resampled_grps.append(resampled)



    if not resampled_grps:
        raise ValueError("No items available for forecasting")
    model_input = pd.concat(resampled_grps, ignore_index= True)
    if model_input.empty:
        raise ValueError("No complete periods available for forecasting")

    prediction_length  = 30 if freq.upper()=="D"else 4
    return model_input, prediction_length, covariates








    
    












            













            