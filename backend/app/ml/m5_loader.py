import os
import pandas as pd
from typing import Dict, Any, Optional

def load_m5_item_series(
    m5_dir: str,
    item_id: str,
    store_id: str = "CA_1",
    max_days: int = 365,
) -> pd.DataFrame:
    """
    Preprocesses Walmart M5 Forecasting dataset files
    (sales_train_validation.csv, calendar.csv, sell_prices.csv)
    into PriceWise's normalized daily format:
    sale_date, product_id, category, quantity_sold, selling_price.
    """
    sales_path = os.path.join(m5_dir, "sales_train_validation.csv")
    cal_path = os.path.join(m5_dir, "calendar.csv")
    prices_path = os.path.join(m5_dir, "sell_prices.csv")

    for p in [sales_path, cal_path, prices_path]:
        if not os.path.exists(p):
            raise FileNotFoundError(
                f"M5 dataset file not found: {p}. Place sales_train_validation.csv, "
                "calendar.csv, and sell_prices.csv in the M5 folder to benchmark M5."
            )

    sales_df = pd.read_csv(sales_path)
    row = sales_df[(sales_df["item_id"] == item_id) & (sales_df["store_id"] == store_id)]
    if row.empty:
        raise ValueError(f"Item {item_id} in store {store_id} not found in M5 sales_train_validation.csv.")

    d_cols = [c for c in sales_df.columns if c.startswith("d_")]
    if max_days and len(d_cols) > max_days:
        d_cols = d_cols[-max_days:]

    melted = row[["item_id", "cat_id", "store_id"] + d_cols].melt(
        id_vars=["item_id", "cat_id", "store_id"],
        var_name="d",
        value_name="quantity_sold"
    )

    cal_df = pd.read_csv(cal_path, usecols=["d", "date", "wm_yr_wk"])
    merged = melted.merge(cal_df, on="d", how="left")

    prices_df = pd.read_csv(prices_path)
    prices_sub = prices_df[(prices_df["item_id"] == item_id) & (prices_df["store_id"] == store_id)]
    merged = merged.merge(prices_sub[["wm_yr_wk", "sell_price"]], on="wm_yr_wk", how="left")

    merged["sale_date"] = pd.to_datetime(merged["date"])
    merged["selling_price"] = merged["sell_price"].ffill().bfill().fillna(1.0)
    merged["category"] = merged["cat_id"]
    merged["product_id"] = merged["item_id"]
    merged["discount_pct"] = 0.0
    merged["promotion"] = "None"

    return merged[[
        "sale_date", "product_id", "category", "quantity_sold", "selling_price", "discount_pct", "promotion"
    ]].sort_values("sale_date").reset_index(drop=True)
