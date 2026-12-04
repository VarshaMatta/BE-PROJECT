from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from app.ml.feature_engineering import compute_metrics

DEFAULT_ELASTICITY = -1.2
DEFAULT_PROMO_UPLIFT = 1.10


def _exp_weighted_mean(values: np.ndarray, decay: float = 0.12) -> float:
    """Computes a recency-weighted mean giving higher weight to newer observations."""
    if len(values) == 0:
        return 0.0
    if len(values) == 1:
        return max(0.0, float(values[0]))
    ages = np.arange(len(values) - 1, -1, -1, dtype=float)
    weights = np.exp(-decay * ages)
    weight_sum = float(np.sum(weights))
    if weight_sum <= 1e-9:
        return max(0.0, float(np.mean(values)))
    return max(0.0, float(np.sum(values * weights) / weight_sum))


def _compute_dow_factors(daily_df: pd.DataFrame) -> Dict[int, float]:
    """
    Computes dampened day-of-week seasonal multipliers when at least 7 daily
    observations exist; returns neutral 1.0 factors otherwise.
    """
    factors = {dow: 1.0 for dow in range(7)}
    if daily_df.empty or len(daily_df) < 7:
        return factors

    overall_mean = float(daily_df["quantity_sold"].mean())
    if overall_mean <= 1e-6:
        return factors

    temp = daily_df.copy()
    temp["dow"] = pd.to_datetime(temp["sale_date"]).dt.dayofweek
    dow_means = temp.groupby("dow")["quantity_sold"].mean().to_dict()
    for dow in range(7):
        if dow in dow_means:
            raw_ratio = float(dow_means[dow]) / overall_mean
            # Shrink halfway toward 1.0 and clamp to avoid extreme small-sample swings
            shrunk = 0.5 + 0.5 * raw_ratio
            factors[dow] = round(float(np.clip(shrunk, 0.70, 1.40)), 4)
    return factors


def _compute_promo_uplift(obs_df: pd.DataFrame) -> Tuple[float, str]:
    """
    Estimates a dampened promotional uplift multiplier from historical promo vs
    non-promo rows when both exist; otherwise returns a conservative default.
    """
    if obs_df.empty or "is_promo" not in obs_df.columns:
        return DEFAULT_PROMO_UPLIFT, "conservative +10% statistical uplift prior"

    promo_rows = obs_df[obs_df["is_promo"] == 1]["quantity_sold"]
    non_promo_rows = obs_df[obs_df["is_promo"] == 0]["quantity_sold"]
    if len(promo_rows) >= 2 and len(non_promo_rows) >= 2:
        base_mean = float(non_promo_rows.mean())
        if base_mean > 1e-6:
            observed_ratio = float(promo_rows.mean()) / base_mean
            shrunk = 1.0 + 0.5 * (observed_ratio - 1.0)
            clamped = round(float(np.clip(shrunk, 1.0, 1.35)), 4)
            return clamped, "dampened historical promotion uplift"

    return DEFAULT_PROMO_UPLIFT, "conservative +10% statistical uplift prior"


def compute_elasticity_demand(
    base_demand: float,
    anchor_price: float,
    candidate_price: float,
    elasticity: float = DEFAULT_ELASTICITY,
) -> float:
    """Applies bounded constant-elasticity demand approximation around anchor price."""
    if base_demand <= 0:
        return 0.0
    if anchor_price <= 0 or candidate_price <= 0:
        return max(0.0, float(base_demand))
    ratio = float(np.clip(candidate_price / anchor_price, 0.40, 2.50))
    return max(0.0, float(base_demand) * (ratio ** elasticity))


def build_statistical_forecast_artifact(
    shop_id: int,
    product_id: int,
    daily_df: pd.DataFrame,
    prior_daily_demand: float = 1.0,
    prior_price: float = 0.0,
    prior_source: str = "conservative cold-start baseline",
    explicit_request: bool = False,
) -> Dict[str, Any]:
    """
    Builds and chronologically evaluates a statistical fallback forecaster when
    daily observations are insufficient for ML training (< 12 days) or Cold Start (0 days).
    """
    n_days = len(daily_df)
    comparisons: List[Dict[str, Any]] = []
    test_series: List[Dict[str, Any]] = []

    if n_days == 0:
        base_level = max(0.1, float(prior_daily_demand))
        anchor_price = float(prior_price) if prior_price and prior_price > 0 else 0.0
        dow_factors = {dow: 1.0 for dow in range(7)}
        fallback_method = f"Cold-Start Statistical Prior ({prior_source})"
        fallback_reason = (
            f"No past sales records exist for this product yet (Cold Start). "
            f"Using {prior_source} ({round(base_level, 2)} units/day) until sales history is recorded."
        )
        split_summary = "No historical observations available (Cold-Start Statistical Prior)"
        train_rows, val_rows, test_rows = 0, 0, 0
    else:
        qtys = daily_df["quantity_sold"].to_numpy(dtype=float)
        prices = daily_df["selling_price"].to_numpy(dtype=float)
        base_level = _exp_weighted_mean(qtys)
        anchor_price = float(prices[-1]) if len(prices) > 0 and prices[-1] > 0 else float(prior_price or 0.0)
        dow_factors = _compute_dow_factors(daily_df)
        has_dow = n_days >= 7
        fallback_method = (
            "Recency-Weighted Mean + Day-of-Week Seasonality"
            if has_dow
            else "Recency-Weighted Moving Average (EWMA)"
        )
        if explicit_request:
            fallback_reason = (
                f"Statistical Fallback selected by user ({n_days} days of sales history) "
                f"using {fallback_method}."
            )
        else:
            fallback_reason = (
                f"Only {n_days} day(s) of sales history available (ML models require at least 12 days). "
                f"Automatically using {fallback_method}."
            )

        # Evaluate chronologically against a simple equal-weight mean benchmark when >= 4 days exist
        if n_days >= 4:
            test_size = max(1, n_days // 4)
            train_df = daily_df.iloc[:-test_size].reset_index(drop=True)
            test_df = daily_df.iloc[-test_size:].reset_index(drop=True)
            train_rows, val_rows, test_rows = len(train_df), 0, len(test_df)
            split_summary = f"Chronological fallback holdout ({train_rows} train, {test_rows} test)"

            train_dow = _compute_dow_factors(train_df)
            running_hist = list(train_df["quantity_sold"].to_numpy(dtype=float))
            simple_preds = []
            stat_preds = []
            for _, row in test_df.iterrows():
                dow = int(pd.to_datetime(row["sale_date"]).dayofweek)
                simple_mean = max(0.0, float(np.mean(running_hist)))
                ewma = _exp_weighted_mean(np.asarray(running_hist, dtype=float))
                stat_pred = max(0.0, ewma * train_dow.get(dow, 1.0))
                simple_preds.append(simple_mean)
                stat_preds.append(stat_pred)
                running_hist.append(float(row["quantity_sold"]))

            y_test = test_df["quantity_sold"].to_numpy(dtype=float)
            stat_m = compute_metrics(y_test, np.asarray(stat_preds))
            simple_m = compute_metrics(y_test, np.asarray(simple_preds))
            comparisons = [
                {
                    "model_name": "Simple Moving Average",
                    "val_mae": simple_m["mae"],
                    "val_rmse": simple_m["rmse"],
                    "val_wape": simple_m["wape"],
                    "mae": simple_m["mae"],
                    "rmse": simple_m["rmse"],
                    "wape": simple_m["wape"],
                    "is_selected": False,
                },
                {
                    "model_name": "Statistical Fallback",
                    "val_mae": stat_m["mae"],
                    "val_rmse": stat_m["rmse"],
                    "val_wape": stat_m["wape"],
                    "mae": stat_m["mae"],
                    "rmse": stat_m["rmse"],
                    "wape": stat_m["wape"],
                    "is_selected": True,
                },
            ]
            for idx, (_, row) in enumerate(test_df.iterrows()):
                test_series.append({
                    "date": pd.to_datetime(row["sale_date"]).strftime("%d %b %y"),
                    "actual": round(float(row["quantity_sold"]), 2),
                    "predicted": round(float(stat_preds[idx]), 2),
                    "baseline_naive": round(float(simple_preds[idx]), 2),
                })
        else:
            train_rows, val_rows, test_rows = n_days, 0, 0
            split_summary = f"Direct statistical estimate from {n_days} day(s) of sales (too few rows for holdout test)"

    return {
        "shop_id": shop_id,
        "product_id": product_id,
        "selected_model": "Statistical Fallback",
        "is_fallback": True,
        "fallback_method": fallback_method,
        "fallback_reason": fallback_reason,
        "prior_source": prior_source if n_days == 0 else "product_history",
        "estimator": None,
        "base_daily_demand": round(float(base_level), 4),
        "anchor_price": round(float(anchor_price), 2),
        "dow_factors": dow_factors,
        "history_days": n_days,
        "comparisons": comparisons,
        "feature_importances": [],
        "test_series": test_series,
        "split_summary": split_summary,
        "train_rows": train_rows,
        "val_rows": val_rows,
        "test_rows": test_rows,
        "trained_at": datetime.utcnow().isoformat(),
    }


def predict_7d_from_statistical_artifact(
    artifact: Dict[str, Any],
    daily_df: pd.DataFrame,
    planned_price: Optional[float] = None,
    planned_discount_pct: float = 0.0,
) -> Dict[str, Any]:
    """Generates a 7-day forecast from a Statistical Fallback artifact."""
    base_daily = float(artifact.get("base_daily_demand", 1.0))
    anchor_price = float(artifact.get("anchor_price", 0.0))
    dow_factors = artifact.get("dow_factors") or {d: 1.0 for d in range(7)}

    if not daily_df.empty:
        last_date = pd.to_datetime(daily_df["sale_date"].iloc[-1])
        last_price = float(daily_df["selling_price"].iloc[-1])
    else:
        last_date = pd.Timestamp.utcnow().normalize()
        last_price = anchor_price if anchor_price > 0 else 50.0

    target_price = float(planned_price) if planned_price and planned_price > 0 else last_price
    ref_price = anchor_price if anchor_price > 0 else last_price

    # Adjust base level conservatively if user asks for a different planned price or promo
    adj_base = compute_elasticity_demand(base_daily, ref_price, target_price)
    if planned_discount_pct > 0 and (ref_price <= 0 or target_price >= ref_price * 0.99):
        adj_base *= DEFAULT_PROMO_UPLIFT

    forecasts = []
    for step in range(1, 8):
        next_date = last_date + timedelta(days=step)
        dow = int(next_date.dayofweek)
        pred_q = max(0.0, adj_base * float(dow_factors.get(dow, 1.0)))
        forecasts.append({
            "day_index": step,
            "date": next_date.strftime("%Y-%m-%d"),
            "date_label": next_date.strftime("%a, %d %b"),
            "predicted_demand": round(pred_q, 2),
            "assumed_price": round(target_price, 2),
        })

    total_7_day_demand = round(sum(f["predicted_demand"] for f in forecasts), 2)
    avg_daily_forecast = round(total_7_day_demand / 7.0, 2)

    return {
        "selected_model": "Statistical Fallback",
        "is_fallback": True,
        "fallback_method": artifact.get("fallback_method", "Statistical Baseline"),
        "fallback_reason": artifact.get("fallback_reason", ""),
        "artifact_loaded": True,
        "artifact_path": artifact.get("artifact_path"),
        "trained_at": artifact.get("trained_at"),
        "horizon_days": 7,
        "total_7_day_demand": total_7_day_demand,
        "avg_daily_forecast": avg_daily_forecast,
        "forecasts": forecasts,
        "comparisons": artifact.get("comparisons", []),
        "feature_importances": [],
        "split_summary": artifact.get("split_summary", ""),
    }


def build_statistical_price_response_artifact(
    shop_id: int,
    product_id: int,
    obs_df: pd.DataFrame,
    mrp: float,
    prior_daily_demand: float = 1.0,
    prior_price: float = 0.0,
    prior_source: str = "conservative cold-start baseline",
    explicit_request: bool = False,
) -> Dict[str, Any]:
    """
    Builds a Statistical Fallback price-response artifact when observations are too
    sparse (< 8 rows) or historical price variation is absent (< 2 distinct prices).
    """
    n_obs = len(obs_df)
    distinct_prices = int(obs_df["selling_price"].round(2).nunique()) if n_obs > 0 else 0
    price_std = float(obs_df["selling_price"].std()) if n_obs > 1 else 0.0
    promo_count = int((obs_df["is_promo"] == 1).sum()) if n_obs > 0 else 0

    if n_obs == 0:
        base_daily = max(0.1, float(prior_daily_demand))
        anchor_price = float(prior_price) if prior_price and prior_price > 0 else (mrp or 50.0)
        demand_std = max(1.5, base_daily * 0.40)
        promo_uplift, promo_source = DEFAULT_PROMO_UPLIFT, "conservative +10% statistical uplift prior"
        fallback_reason = (
            f"No historical sales records exist yet (Cold Start). Using {prior_source} "
            f"with constant price-elasticity ({DEFAULT_ELASTICITY}) approximation."
        )
    else:
        qtys = obs_df["quantity_sold"].to_numpy(dtype=float)
        base_daily = max(0.1, _exp_weighted_mean(qtys))
        anchor_price = float(obs_df["selling_price"].iloc[-1])
        demand_std = max(1.0, float(np.std(qtys, ddof=1))) if n_obs > 1 else max(1.5, base_daily * 0.35)
        promo_uplift, promo_source = _compute_promo_uplift(obs_df)
        if explicit_request:
            fallback_reason = "Statistical Elasticity Fallback selected by user."
        elif n_obs < 8:
            fallback_reason = (
                f"Only {n_obs} historical observation(s) available (ML price-response requires at least 8). "
                f"Using Statistical Elasticity Fallback (elasticity = {DEFAULT_ELASTICITY}, {promo_source})."
            )
        else:
            fallback_reason = (
                f"Only {distinct_prices} historical price level recorded — ML models cannot split on price changes. "
                f"Using Statistical Elasticity Fallback (elasticity = {DEFAULT_ELASTICITY}, {promo_source})."
            )

    warnings = [fallback_reason]
    if distinct_prices < 3:
        warnings.append(
            f"Low historical price variation ({distinct_prices} distinct price(s), std=₹{price_std:.2f}). "
            "Price sensitivity is approximated statistically and carries wider uncertainty."
        )
    if promo_count == 0:
        warnings.append(
            "No historical promotional observations recorded. Promotional scenarios use a conservative +10% uplift prior."
        )

    comparisons: List[Dict[str, Any]] = []
    if n_obs >= 4:
        test_size = max(1, n_obs // 4)
        train_df = obs_df.iloc[:-test_size]
        test_df = obs_df.iloc[-test_size:]
        train_base = max(0.1, _exp_weighted_mean(train_df["quantity_sold"].to_numpy(dtype=float)))
        train_anchor = float(train_df["selling_price"].mean())
        train_uplift, _ = _compute_promo_uplift(train_df)
        preds = []
        for _, row in test_df.iterrows():
            est_q = compute_elasticity_demand(train_base, train_anchor, float(row["selling_price"]))
            if int(row.get("is_promo", 0)) == 1:
                est_q *= train_uplift
            preds.append(est_q)
        m = compute_metrics(test_df["quantity_sold"].to_numpy(dtype=float), np.asarray(preds))
        comparisons.append({
            "model_name": "Statistical Fallback",
            "mae": m["mae"],
            "rmse": m["rmse"],
            "wape": m["wape"],
            "is_selected": True,
        })

    return {
        "shop_id": shop_id,
        "product_id": product_id,
        "selected_model": "Statistical Fallback",
        "is_fallback": True,
        "fallback_method": f"Constant-Elasticity ({DEFAULT_ELASTICITY}) + Promo Prior",
        "fallback_reason": fallback_reason,
        "estimator": None,
        "mrp": mrp,
        "base_daily_demand": round(float(base_daily), 4),
        "anchor_price": round(float(anchor_price), 2),
        "elasticity": DEFAULT_ELASTICITY,
        "promo_uplift": promo_uplift,
        "demand_std": round(float(demand_std), 3),
        "distinct_prices": distinct_prices,
        "price_std": round(price_std, 2),
        "promo_count": promo_count,
        "sufficient_variation": False,
        "warnings": warnings,
        "comparisons": comparisons,
        "promo_breakdown": None,
        "residual_rmse": round(float(demand_std), 3),
        "baseline_rolling_7": round(float(base_daily), 3),
        "train_rows": max(0, n_obs - (max(1, n_obs // 4) if n_obs >= 4 else 0)),
        "test_rows": max(1, n_obs // 4) if n_obs >= 4 else 0,
        "trained_at": datetime.utcnow().isoformat(),
    }


def estimate_grid_from_statistical_artifact(
    artifact: Dict[str, Any],
    prices: List[float],
    ref_mrp: float,
    current_price: float,
) -> List[Dict[str, Any]]:
    """Evaluates price x promotion candidate grid using a Statistical Fallback artifact."""
    base_daily = float(artifact.get("base_daily_demand", 1.0))
    anchor_price = float(artifact.get("anchor_price", current_price))
    if anchor_price <= 0:
        anchor_price = current_price if current_price > 0 else ref_mrp
    elasticity = float(artifact.get("elasticity", DEFAULT_ELASTICITY))
    promo_uplift = float(artifact.get("promo_uplift", DEFAULT_PROMO_UPLIFT))
    demand_std = max(1.0, float(artifact.get("demand_std", 2.0)))

    scenarios: List[Dict[str, Any]] = []
    for p in prices:
        disc_vs_mrp = max(0.0, round(((ref_mrp - p) / ref_mrp) * 100.0, 1)) if ref_mrp > 0 else 0.0
        base_p_demand = compute_elasticity_demand(base_daily, anchor_price, p, elasticity=elasticity)
        distance_penalty = min(0.50, abs(p - anchor_price) / max(anchor_price, 1.0))
        std_err = demand_std * (1.0 + distance_penalty)

        for promo_label, uplift, disc_pct in [
            ("No Promotion", 1.0, 0.0),
            ("Percentage Discount", promo_uplift, disc_vs_mrp),
        ]:
            if promo_label == "Percentage Discount" and disc_pct <= 0.0:
                continue

            pred_daily = max(0.0, float(base_p_demand * uplift))
            low_daily = max(0.0, round(pred_daily - 1.28 * std_err, 2))
            high_daily = round(pred_daily + 1.28 * std_err, 2)

            scenarios.append({
                "candidate_price": p,
                "promotion_type": promo_label,
                "discount_pct": disc_pct,
                "estimated_daily_demand": round(pred_daily, 2),
                "estimated_7d_demand": round(pred_daily * 7.0, 2),
                "uncertainty_low_daily": low_daily,
                "uncertainty_high_daily": high_daily,
                "estimated_daily_revenue": round(p * pred_daily, 2),
            })

    return scenarios
