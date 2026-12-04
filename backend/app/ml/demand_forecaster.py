import os
import joblib
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sklearn.ensemble import RandomForestRegressor

try:
    from xgboost import XGBRegressor
    HAS_XGBOOST = True
except Exception:
    HAS_XGBOOST = False

from app.ml.feature_engineering import (
    SAVED_MODELS_DIR,
    FORECAST_FEATURE_COLS,
    prepare_daily_series,
    engineer_forecasting_features,
    compute_metrics,
)
from app.ml.statistical_fallback import (
    build_statistical_forecast_artifact,
    predict_7d_from_statistical_artifact,
)


class SeasonalNaiveForecaster:
    """Baseline forecasting model predicting demand from same day last week (lag_7)."""

    def fit(self, X: pd.DataFrame, y: pd.Series):
        self.fallback_mean_ = float(y.mean()) if len(y) > 0 else 0.0
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if "lag_7" in X.columns:
            return np.maximum(0.0, X["lag_7"].to_numpy(dtype=float))
        return np.full(len(X), max(0.0, self.fallback_mean_))


class DemandForecasterPipeline:
    """
    Module 3 — Demand Forecasting Pipeline (7-day horizon).
    Trains and compares Seasonal Naive, Random Forest, and XGBoost chronologically,
    evaluates MAE / RMSE / WAPE, saves selected model via Joblib, and loads it for
    next 7-day demand predictions.
    """

    @staticmethod
    def get_artifact_path(shop_id: int, product_id: int) -> str:
        return os.path.join(SAVED_MODELS_DIR, f"forecast_shop_{shop_id}_prod_{product_id}.joblib")

    @staticmethod
    def train_and_evaluate(
        shop_id: int,
        product_id: int,
        sales_records: List[Any],
        preferred_model: Optional[str] = None,
        prior_daily_demand: float = 1.0,
        prior_price: float = 0.0,
        prior_source: str = "conservative cold-start baseline",
    ) -> Dict[str, Any]:
        daily_df = prepare_daily_series(sales_records)
        artifact_path = DemandForecasterPipeline.get_artifact_path(shop_id, product_id)
        explicit_fallback = (preferred_model == "Statistical Fallback")

        use_fallback = explicit_fallback or daily_df.empty or len(daily_df) < 12
        model_df = pd.DataFrame()
        if not use_fallback:
            feat_df = engineer_forecasting_features(daily_df)

            # Drop initial warmup rows when history is long enough
            if len(feat_df) >= 35:
                model_df = feat_df.iloc[14:].reset_index(drop=True)
            else:
                model_df = feat_df.iloc[1:].reset_index(drop=True)

            if len(model_df) < 10:
                use_fallback = True

        if use_fallback:
            artifact = build_statistical_forecast_artifact(
                shop_id=shop_id,
                product_id=product_id,
                daily_df=daily_df,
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
                "split_summary": artifact["split_summary"],
                "train_rows": artifact["train_rows"],
                "test_rows": artifact["test_rows"],
                "comparisons": artifact["comparisons"],
                "feature_importances": [],
                "test_series": artifact["test_series"],
                "trained_at": artifact["trained_at"],
            }

        n = len(model_df)

        # Chronological split: Train / Validation / Test
        if n >= 35:
            train_end = int(n * 0.70)
            val_end = int(n * 0.85)
            train_df = model_df.iloc[:train_end]
            val_df = model_df.iloc[train_end:val_end]
            test_df = model_df.iloc[val_end:]
            split_summary = f"Chronological 70/15/15 split ({len(train_df)} train, {len(val_df)} val, {len(test_df)} test)"
        else:
            train_end = max(6, int(n * 0.75))
            train_df = model_df.iloc[:train_end]
            val_df = model_df.iloc[train_end:]
            test_df = model_df.iloc[train_end:]
            split_summary = f"Chronological 75/25 split ({len(train_df)} train, {len(test_df)} test)"

        X_train, y_train = train_df[FORECAST_FEATURE_COLS], train_df["quantity_sold"]
        X_val, y_val = val_df[FORECAST_FEATURE_COLS], val_df["quantity_sold"]
        X_test, y_test = test_df[FORECAST_FEATURE_COLS], test_df["quantity_sold"]

        candidates = {
            "Seasonal Naive": SeasonalNaiveForecaster(),
            "Random Forest": RandomForestRegressor(
                n_estimators=120, max_depth=8, min_samples_leaf=2, random_state=42
            ),
        }
        if HAS_XGBOOST:
            candidates["XGBoost"] = XGBRegressor(
                n_estimators=120, max_depth=4, learning_rate=0.08, subsample=0.9, random_state=42
            )

        comparisons = []
        fitted_models = {}
        test_predictions_map = {}

        for name, est in candidates.items():
            est.fit(X_train, y_train)
            val_preds = np.maximum(0.0, est.predict(X_val))
            test_preds = np.maximum(0.0, est.predict(X_test))

            val_metrics = compute_metrics(y_val.to_numpy(), val_preds)
            test_metrics = compute_metrics(y_test.to_numpy(), test_preds)

            fitted_models[name] = est
            test_predictions_map[name] = test_preds
            comparisons.append({
                "model_name": name,
                "val_mae": val_metrics["mae"],
                "val_rmse": val_metrics["rmse"],
                "val_wape": val_metrics["wape"],
                "mae": test_metrics["mae"],
                "rmse": test_metrics["rmse"],
                "wape": test_metrics["wape"],
                "is_selected": False,
            })

        # Select best model (either user preferred if valid, or lowest validation WAPE/RMSE)
        if preferred_model and preferred_model in fitted_models:
            selected_name = preferred_model
        else:
            best_row = min(comparisons, key=lambda c: (c["val_wape"], c["val_rmse"]))
            selected_name = best_row["model_name"]

        for row in comparisons:
            row["is_selected"] = (row["model_name"] == selected_name)

        # Refit selected ML model on Train+Val (or full train_df+val_df before final deployment)
        # Keep holdout evaluation honest: metrics reported above are strictly out-of-sample test metrics!
        # Now refit selected estimator on all available history for forward 7-day forecast
        final_estimator = candidates[selected_name]
        X_full = model_df[FORECAST_FEATURE_COLS]
        y_full = model_df["quantity_sold"]
        final_estimator.fit(X_full, y_full)

        # Feature importances if tree-based
        feature_importances = []
        if hasattr(final_estimator, "feature_importances_"):
            imps = final_estimator.feature_importances_
            pairs = sorted(zip(FORECAST_FEATURE_COLS, imps), key=lambda x: x[1], reverse=True)
            feature_importances = [
                {"feature": f, "importance": round(float(imp) * 100.0, 2)} for f, imp in pairs[:8]
            ]

        artifact_path = DemandForecasterPipeline.get_artifact_path(shop_id, product_id)
        artifact = {
            "shop_id": shop_id,
            "product_id": product_id,
            "selected_model": selected_name,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "estimator": final_estimator,
            "feature_cols": FORECAST_FEATURE_COLS,
            "comparisons": comparisons,
            "feature_importances": feature_importances,
            "split_summary": split_summary,
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
            "trained_at": datetime.utcnow().isoformat(),
        }
        joblib.dump(artifact, artifact_path)

        # Prepare test actual vs predicted series for chart visualization
        selected_test_preds = test_predictions_map[selected_name]
        naive_test_preds = test_predictions_map["Seasonal Naive"]
        test_series = []
        for idx, (_, row) in enumerate(test_df.iterrows()):
            test_series.append({
                "date": row["sale_date"].strftime("%d %b %y"),
                "actual": round(float(row["quantity_sold"]), 2),
                "predicted": round(float(selected_test_preds[idx]), 2),
                "baseline_naive": round(float(naive_test_preds[idx]), 2),
            })

        return {
            "selected_model": selected_name,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "artifact_path": artifact_path,
            "split_summary": split_summary,
            "train_rows": len(train_df),
            "test_rows": len(test_df),
            "comparisons": comparisons,
            "feature_importances": feature_importances,
            "test_series": test_series,
            "trained_at": artifact["trained_at"],
        }

    @staticmethod
    def predict_next_7_days(
        shop_id: int,
        product_id: int,
        sales_records: List[Any],
        planned_price: Optional[float] = None,
        planned_discount_pct: float = 0.0,
        prior_daily_demand: float = 1.0,
        prior_price: float = 0.0,
        prior_source: str = "conservative cold-start baseline",
    ) -> Dict[str, Any]:
        artifact_path = DemandForecasterPipeline.get_artifact_path(shop_id, product_id)
        daily_df = prepare_daily_series(sales_records)

        if not os.path.exists(artifact_path):
            DemandForecasterPipeline.train_and_evaluate(
                shop_id,
                product_id,
                sales_records,
                prior_daily_demand=prior_daily_demand,
                prior_price=prior_price,
                prior_source=prior_source,
            )

        artifact = joblib.load(artifact_path)

        # Upgrade automatic fallback if sufficient history has since been uploaded
        if artifact.get("is_fallback") and not artifact.get("explicit_fallback") and len(daily_df) >= 12:
            DemandForecasterPipeline.train_and_evaluate(
                shop_id,
                product_id,
                sales_records,
                prior_daily_demand=prior_daily_demand,
                prior_price=prior_price,
                prior_source=prior_source,
            )
            artifact = joblib.load(artifact_path)

        if artifact.get("is_fallback") or artifact.get("estimator") is None or daily_df.empty:
            if not artifact.get("is_fallback") and daily_df.empty:
                DemandForecasterPipeline.train_and_evaluate(
                    shop_id,
                    product_id,
                    sales_records,
                    prior_daily_demand=prior_daily_demand,
                    prior_price=prior_price,
                    prior_source=prior_source,
                )
                artifact = joblib.load(artifact_path)
            artifact["artifact_path"] = artifact_path
            return predict_7d_from_statistical_artifact(
                artifact=artifact,
                daily_df=daily_df,
                planned_price=planned_price,
                planned_discount_pct=planned_discount_pct,
            )

        estimator = artifact["estimator"]
        selected_model = artifact["selected_model"]

        history_qtys = list(daily_df["quantity_sold"].to_numpy(dtype=float))
        last_date = pd.to_datetime(daily_df["sale_date"].iloc[-1])
        last_price = float(daily_df["selling_price"].iloc[-1])
        target_price = float(planned_price) if planned_price and planned_price > 0 else last_price
        is_promo = 1 if planned_discount_pct > 0 else 0

        forecasts = []
        for step in range(1, 8):
            next_date = last_date + timedelta(days=step)
            lag_1 = history_qtys[-1]
            lag_7 = history_qtys[-7] if len(history_qtys) >= 7 else lag_1
            lag_14 = history_qtys[-14] if len(history_qtys) >= 14 else lag_7
            window_7 = history_qtys[-7:]
            window_14 = history_qtys[-14:]
            rolling_mean_7 = float(np.mean(window_7))
            rolling_std_7 = float(np.std(window_7, ddof=1)) if len(window_7) > 1 else 0.0
            rolling_mean_14 = float(np.mean(window_14))

            prev_p = last_price if step == 1 else target_price
            price_chg = ((target_price - prev_p) / prev_p * 100.0) if prev_p > 0 else 0.0

            dow = next_date.dayofweek
            row_features = pd.DataFrame([{
                "lag_1": lag_1,
                "lag_7": lag_7,
                "lag_14": lag_14,
                "rolling_mean_7": rolling_mean_7,
                "rolling_std_7": rolling_std_7,
                "rolling_mean_14": rolling_mean_14,
                "day_of_week": dow,
                "is_weekend": 1 if dow >= 5 else 0,
                "day_of_month": next_date.day,
                "month": next_date.month,
                "week_of_year": int(next_date.isocalendar().week),
                "selling_price": target_price,
                "price_change_pct": price_chg,
                "discount_pct": planned_discount_pct,
                "is_promo": is_promo,
            }])

            pred_q = max(0.0, float(estimator.predict(row_features)[0]))
            history_qtys.append(pred_q)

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
            "selected_model": selected_model,
            "is_fallback": False,
            "fallback_method": None,
            "fallback_reason": None,
            "artifact_loaded": True,
            "artifact_path": artifact_path,
            "trained_at": artifact.get("trained_at"),
            "horizon_days": 7,
            "total_7_day_demand": total_7_day_demand,
            "avg_daily_forecast": avg_daily_forecast,
            "forecasts": forecasts,
            "comparisons": artifact.get("comparisons", []),
            "feature_importances": artifact.get("feature_importances", []),
            "split_summary": artifact.get("split_summary", ""),
        }
