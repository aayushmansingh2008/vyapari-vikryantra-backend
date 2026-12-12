# imports
#data handling and meths
#print(" numpy works", np.__version__)
import pandas as pd

#Pretained Forecasting
from chronos import Chronos2Pipeline

#Feature atrribution

#for accuracy

#start
#data cleaning and readabilty

#seeing the position of headers
'''raw = pd.read_excel("Daybook.xlsx", sheet_name="Sales Register", skiprows=9, header=None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)
print(raw.head(25))'''
#to skip the starting 9 rows
def run_legacy(file_path):
    df = pd.read_excel(file_path, sheet_name="Sales Register", skiprows=9, header=None )

    #making the columns labeled
    df.columns = ["Date", "Particulars", "Quantity", "Rate", "Vch_type_Or_Amount", "Vch_No", "Debit", "Credit"]
    #,making hte sales of product show date in a particular bill

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").ffill()

    #coverting quantity and rate to number
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["Rate"] = pd.to_numeric(df["Rate"], errors= "coerce")

    items_df = df.dropna(subset=["Quantity", "Rate"]).copy()

    clean_sales = items_df[["Date", "Particulars", "Quantity"]].rename(columns={
                "Date": "timestamp",
                "Particulars": "item_id",
                "Quantity": "target"
                })

    clean_sales["item_id"] = clean_sales["item_id"].str.strip().str.upper()
    top_items = clean_sales.groupby("item_id")["target"].sum().nlargest(5).index
    sub_df = clean_sales[clean_sales["item_id"].isin(top_items)].copy()

    # combine multiple bills on same day to have a total sales of an itemin a day
    daily_df = sub_df.groupby(["item_id", "timestamp"], as_index=False)["target"].sum()

    # missing calendar dates are filled
    end_date = daily_df["timestamp"].max()
    filled_list = []

    for item, group in daily_df.groupby("item_id"):
        #full_dates = pd.date_range(start=group["timestamp"].min(), end=end_date, freq="D")
        weekly = group.set_index("timestamp").resample("W")["target"].sum()
        full_weeks = pd.date_range(start =weekly.index.min(), end = end_date, freq ="W")
        weekly = weekly.reindex(full_weeks, fill_value = 0).reset_index()
       # group = group.set_index("timestamp").reindex(full_dates).reset_index()
        #group = group.rename(columns={"index": "timestamp"})
        weekly.columns =["timestamp","target"]
        weekly["item_id"] = item
        #group["target"] = group["target"].fillna(0)
        #filled_list.append(group)
        filled_list.append(weekly)

    context_df = pd.concat(filled_list, ignore_index=True)

    #working with chrunus (kronos of kratos )

    pipeline = Chronos2Pipeline.from_pretrained("autogluon/chronos-2-small", device_map="cpu")

    #predict next thirty days for all 5 products simltanously
    forecast_df = pipeline.predict_df(
        context_df,
        prediction_length=30,
        quantile_levels=[0.1, 0.5, 0.9])
    #forecasting of month


    monthly_summary = forecast_df.groupby("item_id", as_index=False).agg(
            Predictied_30D_Qty=("predictions","sum"),
            Worst_case=("0.1","sum"),
            Best_case=("0.9","sum")).round(0)

    print(monthly_summary)





    return monthly_summary


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("file_path")
    run_legacy(parser.parse_args().file_path)
