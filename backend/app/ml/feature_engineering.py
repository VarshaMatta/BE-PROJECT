import os
import numpy as np
import pandas as pd
from typing import List, Dict, Any, Tuple

SAVED_MODELS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "saved_models")
)
os.makedirs(SAVED_MODELS_DIR, exist_ok=True)

FORECAST_FEATURE_COLS = [
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_std_7",
    "rolling_mean_14",
    "day_of_week",
    "is_weekend",
    "day_of_month",
    "month",
    "week_of_year",
    "selling_price",
    "price_change_pct",
    "discount_pct",
    "is_promo",
]


def prepare_daily_series(sales_records: List[Any]) -> pd.DataFrame:
    """
    Aggregates sales_records into a chronologically ordered daily DataFrame.
    If observations are roughly daily (median gap <= 2 days), reindexes onto a
    continuous daily calendar filling missing days with 0 units and forward-filled price.
    """
    if not sales_records:
        return pd.DataFrame()

    raw = pd.DataFrame([
        {
            "sale_date": pd.to_datetime(r.sale_date),
            "quantity_sold": float(r.quantity_sold),
            "selling_price": float(r.selling_price),
            "discount_pct": float(getattr(r, "discount_pct", 0.0) or 0.0),
            "is_promo": 1 if (
                (getattr(r, "promotion", "None") or "None").strip().lower() not in ["none", "", "no", "0"]
                or float(getattr(r, "discount_pct", 0.0) or 0.0) > 0
            ) else 0,
        }
        for r in sales_records
    ])

    daily = (
        raw.groupby("sale_date", as_index=False)
        .agg({
            "quantity_sold": "sum",
            "selling_price": "mean",
            "discount_pct": "mean",
            "is_promo": "max",
        })
        .sort_values("sale_date")
        .reset_index(drop=True)
    )

    if len(daily) >= 3:
        gaps = daily["sale_date"].diff().dt.days.dropna()
        if not gaps.empty and gaps.median() <= 2.0:
            full_idx = pd.date_range(daily["sale_date"].min(), daily["sale_date"].max(), freq="D")
            daily = daily.set_index("sale_date").reindex(full_idx)
            daily.index.name = "sale_date"
            daily["quantity_sold"] = daily["quantity_sold"].fillna(0.0)
            daily["selling_price"] = daily["selling_price"].ffill().bfill()
            daily["discount_pct"] = daily["discount_pct"].fillna(0.0)
            daily["is_promo"] = daily["is_promo"].fillna(0).astype(int)
            daily = daily.reset_index()

    return daily


def engineer_forecasting_features(daily_df: pd.DataFrame) -> pd.DataFrame:
    """
    Creates lag, rolling (strictly shifted to prevent leakage), calendar,
    and price/promotion features for demand forecasting.
    """
    if daily_df.empty:
        return daily_df.copy()

    df = daily_df.copy().sort_values("sale_date").reset_index(drop=True)

    # Shifted sales lags & rolling statistics (no target leakage)
    shifted_qty = df["quantity_sold"].shift(1)
    df["lag_1"] = shifted_qty.bfill()
    df["lag_7"] = df["quantity_sold"].shift(7).fillna(df["lag_1"])
    df["lag_14"] = df["quantity_sold"].shift(14).fillna(df["lag_7"])

    df["rolling_mean_7"] = shifted_qty.rolling(window=7, min_periods=1).mean().bfill()
    df["rolling_std_7"] = shifted_qty.rolling(window=7, min_periods=1).std().fillna(0.0)
    df["rolling_mean_14"] = shifted_qty.rolling(window=14, min_periods=1).mean().bfill()

    # Calendar features
    df["day_of_week"] = df["sale_date"].dt.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["day_of_month"] = df["sale_date"].dt.day
    df["month"] = df["sale_date"].dt.month
    df["week_of_year"] = df["sale_date"].dt.isocalendar().week.astype(int)

    # Price & promotion features
    prev_price = df["selling_price"].shift(1).bfill()
    df["price_change_pct"] = np.where(
        prev_price > 0, ((df["selling_price"] - prev_price) / prev_price) * 100.0, 0.0
    )

    return df


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """
    Computes MAE, RMSE, and WAPE (%) evaluation metrics.
    """
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)
    if len(y_t) == 0:
        return {"mae": 0.0, "rmse": 0.0, "wape": 0.0}

    errors = y_t - y_p
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))
    denom = float(np.sum(np.abs(y_t)))
    wape = float((np.sum(np.abs(errors)) / denom) * 100.0) if denom > 1e-9 else 0.0

    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "wape": round(wape, 2),
    }
