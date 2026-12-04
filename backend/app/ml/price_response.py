import os
import joblib
import numpy as np
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional
from sklearn.ensemble import RandomForestRegressor

try:
    from xgboost import XGBRegressor
    HAS_XGBOOST = True
except Exception:
    HAS_XGBOOST = False

from app.ml.feature_engineering import SAVED_MODELS_DIR, prepare_daily_series, compute_metrics
from app.ml.statistical_fallback import (
    build_statistical_price_response_artifact,
    estimate_grid_from_statistical_artifact,
)

PRICE_RESPONSE_FEATURES = [
    "selling_price",
    "price_to_mrp_ratio",
    "discount_pct",
    "is_promo",
    "baseline_rolling_7",
    "day_of_week",
    "is_weekend",
    "month",
]

CAUSAL_DISCLAIMER = (
    "Important: Historical observational data identifies associations between price, "
    "promotions, and demand, but does not automatically establish causal price elasticity. "
    "Estimates should be used as decision-support approximations rather than causal guarantees."
)


class PriceResponseEstimator:
    """
    Module 4 — Price-Response Estimation.
    Separate from ordinary demand forecasting. Estimates how product demand varies
    across candidate selling prices and promotion conditions, evaluates models using
    chronological validation, and surfaces uncertainty / insufficient-variation warnings.
    """

    @staticmethod
    def get_artifact_path(shop_id: int, product_id: int) -> str:
        return os.path.join(SAVED_MODELS_DIR, f"price_response_shop_{shop_id}_prod_{product_id}.joblib")

    @staticmethod
    def _build_observation_df(sales_records: List[Any], mrp: float) -> pd.DataFrame:
        daily = prepare_daily_series(sales_records)
        if daily.empty:
            return daily

        df = daily.copy().sort_values("sale_date").reset_index(drop=True)
        shifted_qty = df["quantity_sold"].shift(1)
        df["baseline_rolling_7"] = shifted_qty.rolling(window=7, min_periods=1).mean().bfill()
        ref_mrp = mrp if mrp and mrp > 0 else float(df["selling_price"].max() or 1.0)
        df["price_to_mrp_ratio"] = df["selling_price"] / ref_mrp
        df["day_of_week"] = df["sale_date"].dt.dayofweek
        df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
        df["month"] = df["sale_date"].dt.month
        return df

    @staticmethod
    def train_and_validate(
        shop_id: int,
        product_id: int,
        sales_records: List[Any],
        mrp: float,
        preferred_model: Optional[str] = None,
        prior_daily_demand: float = 1.0,
        prior_price: float = 0.0,
        prior_source: str = "conservative cold-start baseline",
    ) -> Dict[str, Any]:
        obs_df = PriceResponseEstimator._build_observation_df(sales_records, mrp)
        artifact_path = PriceResponseEstimator.get_artifact_path(shop_id, product_id)
        distinct_prices = int(obs_df["selling_price"].round(2).nunique()) if not obs_df.empty else 0
        explicit_fallback = (preferred_model == "Statistical Fallback")

        if explicit_fallback or obs_df.empty or len(obs_df) < 8 or distinct_prices < 2:
            artifact = build_statistical_price_response_artifact(
                shop_id=shop_id,
                product_id=product_id,
                obs_df=obs_df,
                mrp=mrp,
                prior_daily_demand=prior_daily_demand,
                prior_price=prior_price,
                prior_source=prior_source,
                explicit_request=explicit_fallback,
            )
            artifact["explicit_fallback"] = explicit_fallback
            artifact["artifact_path"] = artifact_path
            joblib.dump(artifact, artifact_path)

            return {
                "selected_model": artifact["selected_model"],
                "is_fallback": True,
                "fallback_method": artifact["fallback_method"],
                "fallback_reason": artifact["fallback_reason"],
                "artifact_path": artifact_path,
                "distinct_prices": artifact["distinct_prices"],
                "price_std": artifact["price_std"],
                "promo_observations": artifact["promo_count"],
                "sufficient_price_variation": False,
                "warnings": artifact["warnings"],
                "comparisons": artifact["comparisons"],
                "promo_breakdown": None,
                "train_rows": artifact["train_rows"],
                "test_rows": artifact["test_rows"],
                "causal_disclaimer": CAUSAL_DISCLAIMER,
                "trained_at": artifact["trained_at"],
            }

        price_std = float(obs_df["selling_price"].std()) if len(obs_df) > 1 else 0.0
        promo_count = int((obs_df["is_promo"] == 1).sum())
        sufficient_variation = distinct_prices >= 3 and price_std > 0.01

        warnings = []
        if not sufficient_variation:
            warnings.append(
                f"Low historical price variation detected ({distinct_prices} distinct prices, std=₹{price_std:.2f}). "
                "Price-response curve estimates carry high uncertainty."
            )
        if promo_count == 0:
            warnings.append(
                "No historical promotional observations recorded. Promotional uplift estimates rely on discount-price extrapolation."
            )

        # Chronological validation split (80% train, 20% test)
        model_df = obs_df.iloc[1:].reset_index(drop=True)
        split_idx = max(5, int(len(model_df) * 0.80))
        train_df = model_df.iloc[:split_idx]
        test_df = model_df.iloc[split_idx:] if split_idx < len(model_df) else model_df.iloc[-2:]

        X_train, y_train = train_df[PRICE_RESPONSE_FEATURES], train_df["quantity_sold"]
        X_test, y_test = test_df[PRICE_RESPONSE_FEATURES], test_df["quantity_sold"]

        candidates = {
            "Random Forest": RandomForestRegressor(
                n_estimators=100, max_depth=6, min_samples_leaf=2, random_state=42
            ),
        }
        if HAS_XGBOOST:
            candidates["XGBoost"] = XGBRegressor(
                n_estimators=100, max_depth=3, learning_rate=0.08, subsample=0.9, random_state=42
            )

        comparisons = []
        fitted = {}
        promo_breakdown_map = {}

        for name, est in candidates.items():
            est.fit(X_train, y_train)
            preds = np.maximum(0.0, est.predict(X_test))
            m = compute_metrics(y_test.to_numpy(), preds)
            fitted[name] = est
            comparisons.append({
                "model_name": name,
                "mae": m["mae"],
                "rmse": m["rmse"],
                "wape": m["wape"],
                "is_selected": False,
            })

            # Segment test metrics by promo vs non-promo
            promo_mask = (test_df["is_promo"] == 1).to_numpy()
            no_promo_mask = ~promo_mask
            promo_breakdown_map[name] = {
                "no_promotion": compute_metrics(y_test.to_numpy()[no_promo_mask], preds[no_promo_mask]) if no_promo_mask.any() else None,
                "with_promotion": compute_metrics(y_test.to_numpy()[promo_mask], preds[promo_mask]) if promo_mask.any() else None,
            }

        if preferred_model and preferred_model in fitted:
            selected_name = preferred_model
        else:
            best_row = min(comparisons, key=lambda c: (c["wape"], c["rmse"]))
            selected_name = best_row["model_name"]

        for row in comparisons:
            row["is_selected"] = (row["model_name"] == selected_name)

        selected_metrics = next(c for c in comparisons if c["is_selected"])
        final_est = candidates[selected_name]
        final_est.fit(model_df[PRICE_RESPONSE_FEATURES], model_df["quantity_sold"])

        artifact_path = PriceResponseEstimator.get_artifact_path(shop_id, product_id)
        artifact = {
            "shop_id": shop_id,
            "product_id": product_id,
            "selected_model": selected_name,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "estimator": final_est,
            "mrp": mrp,
            "distinct_prices": distinct_prices,
            "price_std": round(price_std, 2),
            "promo_count": promo_count,
            "sufficient_variation": sufficient_variation,
            "warnings": warnings,
            "comparisons": comparisons,
            "promo_breakdown": promo_breakdown_map[selected_name],
            "residual_rmse": selected_metrics["rmse"],
            "baseline_rolling_7": float(obs_df["baseline_rolling_7"].iloc[-1]),
            "train_rows": len(train_df),
            "test_rows": len(test_df),
            "trained_at": datetime.utcnow().isoformat(),
        }
        joblib.dump(artifact, artifact_path)

        return {
            "selected_model": selected_name,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "artifact_path": artifact_path,
            "distinct_prices": distinct_prices,
            "price_std": round(price_std, 2),
            "promo_observations": promo_count,
            "sufficient_price_variation": sufficient_variation,
            "warnings": warnings,
            "comparisons": comparisons,
            "promo_breakdown": promo_breakdown_map[selected_name],
            "train_rows": len(train_df),
            "test_rows": len(test_df),
            "causal_disclaimer": CAUSAL_DISCLAIMER,
            "trained_at": artifact["trained_at"],
        }

    @staticmethod
    def estimate_price_promotion_grid(
        shop_id: int,
        product_id: int,
        sales_records: List[Any],
        min_price: float,
        max_price: float,
        mrp: float,
        current_price: float,
        num_steps: int = 7,
        preferred_model: Optional[str] = None,
        prior_daily_demand: float = 1.0,
        prior_price: float = 0.0,
        prior_source: str = "conservative cold-start baseline",
        extra_prices: Optional[List[float]] = None,
    ) -> Dict[str, Any]:
        artifact_path = PriceResponseEstimator.get_artifact_path(shop_id, product_id)
        if not os.path.exists(artifact_path) or preferred_model is not None:
            PriceResponseEstimator.train_and_validate(
                shop_id,
                product_id,
                sales_records,
                mrp,
                preferred_model=preferred_model,
                prior_daily_demand=prior_daily_demand,
                prior_price=prior_price,
                prior_source=prior_source,
            )

        artifact = joblib.load(artifact_path)

        # Auto-upgrade fallback artifact when sufficient data & price variation become available
        if artifact.get("is_fallback") and preferred_model != "Statistical Fallback":
            obs_df = PriceResponseEstimator._build_observation_df(sales_records, mrp)
            distinct_now = int(obs_df["selling_price"].round(2).nunique()) if not obs_df.empty else 0
            if len(obs_df) >= 8 and distinct_now >= 2:
                PriceResponseEstimator.train_and_validate(
                    shop_id,
                    product_id,
                    sales_records,
                    mrp,
                    preferred_model=preferred_model,
                    prior_daily_demand=prior_daily_demand,
                    prior_price=prior_price,
                    prior_source=prior_source,
                )
                artifact = joblib.load(artifact_path)

        estimator = artifact.get("estimator")
        selected_model = artifact["selected_model"]
        baseline_rolling_7 = artifact["baseline_rolling_7"]
        residual_rmse = max(1.0, float(artifact.get("residual_rmse", 2.0)))
        ref_mrp = mrp if mrp and mrp > 0 else max(max_price, current_price, 1.0)

        if min_price > max_price:
            prices = [round(current_price, 2)]
        elif min_price == max_price:
            prices = [round(min_price, 2)]
        else:
            prices = sorted(list(set(
                [round(float(p), 2) for p in np.linspace(min_price, max_price, num_steps)]
                + ([round(current_price, 2)] if min_price <= current_price <= max_price else [])
            )))

        if extra_prices:
            prices = sorted(list(set(
                prices + [round(float(p), 2) for p in extra_prices if p is not None and p > 0]
            )))

        if artifact.get("is_fallback") or estimator is None:
            scenarios = estimate_grid_from_statistical_artifact(
                artifact=artifact,
                prices=prices,
                ref_mrp=ref_mrp,
                current_price=current_price,
            )
            return {
                "selected_model": selected_model,
                "is_fallback": True,
                "fallback_method": artifact.get("fallback_method"),
                "fallback_reason": artifact.get("fallback_reason"),
                "sufficient_price_variation": artifact["sufficient_variation"],
                "distinct_prices": artifact["distinct_prices"],
                "price_std": artifact["price_std"],
                "promo_observations": artifact["promo_count"],
                "warnings": artifact["warnings"],
                "comparisons": artifact["comparisons"],
                "promo_breakdown": artifact["promo_breakdown"],
                "causal_disclaimer": CAUSAL_DISCLAIMER,
                "scenarios": scenarios,
                "trained_at": artifact["trained_at"],
            }

        today = datetime.utcnow()
        dow = today.weekday()
        is_wknd = 1 if dow >= 5 else 0
        month = today.month

        scenarios = []
        for p in prices:
            disc_vs_mrp = max(0.0, round(((ref_mrp - p) / ref_mrp) * 100.0, 1)) if ref_mrp > 0 else 0.0
            for promo_label, is_promo_flag, disc_pct in [
                ("No Promotion", 0, 0.0),
                ("Percentage Discount", 1, disc_vs_mrp),
            ]:
                # Skip Percentage Discount if price == MRP (0% discount)
                if promo_label == "Percentage Discount" and disc_pct <= 0.0:
                    continue

                feat_row = pd.DataFrame([{
                    "selling_price": p,
                    "price_to_mrp_ratio": p / ref_mrp,
                    "discount_pct": disc_pct,
                    "is_promo": is_promo_flag,
                    "baseline_rolling_7": baseline_rolling_7,
                    "day_of_week": dow,
                    "is_weekend": is_wknd,
                    "month": month,
                }])

                pred_daily = max(0.0, float(estimator.predict(feat_row)[0]))

                # Uncertainty band estimation
                if hasattr(estimator, "estimators_"):
                    tree_preds = np.array([max(0.0, float(t.predict(feat_row.to_numpy())[0])) for t in estimator.estimators_])
                    std_err = float(np.std(tree_preds))
                else:
                    std_err = residual_rmse * 0.5

                # 7-day projected demand under this price/promo combination
                pred_7d = round(pred_daily * 7.0, 2)
                low_daily = max(0.0, round(pred_daily - 1.28 * std_err, 2))
                high_daily = round(pred_daily + 1.28 * std_err, 2)

                scenarios.append({
                    "candidate_price": p,
                    "promotion_type": promo_label,
                    "discount_pct": disc_pct,
                    "estimated_daily_demand": round(pred_daily, 2),
                    "estimated_7d_demand": pred_7d,
                    "uncertainty_low_daily": low_daily,
                    "uncertainty_high_daily": high_daily,
                    "estimated_daily_revenue": round(p * pred_daily, 2),
                })

        return {
            "selected_model": selected_model,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "sufficient_price_variation": artifact["sufficient_variation"],
            "distinct_prices": artifact["distinct_prices"],
            "price_std": artifact["price_std"],
            "promo_observations": artifact["promo_count"],
            "warnings": artifact["warnings"],
            "comparisons": artifact["comparisons"],
            "promo_breakdown": artifact["promo_breakdown"],
            "causal_disclaimer": CAUSAL_DISCLAIMER,
            "scenarios": scenarios,
            "trained_at": artifact["trained_at"],
        }
