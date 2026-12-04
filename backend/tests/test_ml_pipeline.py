import os
from datetime import date, timedelta
from types import SimpleNamespace
from app.services.csv_service import CSVService
from app.services.product_analysis_service import ProductAnalysisService
from app.ml.demand_forecaster import DemandForecasterPipeline
from app.ml.price_response import PriceResponseEstimator
from app.ml.scenario_evaluator import ScenarioEvaluator
from app.schemas.constraint import ConstraintInput


def _make_synthetic_records(days: int = 90):
    start = date(2026, 1, 1)
    prices = [58.0, 60.0, 64.0, 68.0]
    recs = []
    for i in range(days):
        p = prices[(i // 7) % len(prices)]
        promo = "Percentage Discount" if p < 64.0 else "None"
        disc = round((68.0 - p) / 68.0 * 100.0, 1)
        qty = int(35 * (68.0 / p) + (5 if (start + timedelta(days=i)).weekday() >= 5 else 0))
        recs.append(SimpleNamespace(
            sale_date=start + timedelta(days=i),
            selling_price=p,
            quantity_sold=qty,
            promotion=promo,
            discount_pct=disc,
        ))
    return recs


def test_data_sufficiency_classifier():
    assert ProductAnalysisService.evaluate_sufficiency(0, 0, 0, 0) == "COLD START"
    assert ProductAnalysisService.evaluate_sufficiency(15, 2, 20, 15) == "LIMITED DATA"
    assert ProductAnalysisService.evaluate_sufficiency(60, 4, 90, 55) == "ML READY"


def test_csv_validation_and_cleaning():
    csv_bytes = (
        b"Date,Product_ID,Product_Name,Category,Selling_Price,Units_Sold\n"
        b"2026-01-01,MLK1,Milk,Dairy,60,10\n"
        b"2026-01-01,MLK1,Milk,Dairy,60,10\n"
        b"2026-01-02,MLK1,Milk,Dairy,-5,10\n"
    )
    mapping = {
        "Date": "date",
        "Product_ID": "product_id",
        "Product_Name": "product_name",
        "Category": "category",
        "Selling_Price": "selling_price",
        "Units_Sold": "quantity_sold",
    }
    cleaned_df, summary = CSVService.validate_and_clean(csv_bytes, mapping)
    assert summary["total_rows"] == 3
    assert summary["invalid_rows"] == 1
    assert summary["duplicate_rows"] == 1
    assert summary["valid_rows"] == 1
    assert len(cleaned_df) == 1


def test_demand_forecasting_train_and_7d_predict():
    records = _make_synthetic_records(90)
    res = DemandForecasterPipeline.train_and_evaluate(shop_id=999, product_id=999, sales_records=records)
    assert os.path.exists(res["artifact_path"])
    model_names = {c["model_name"] for c in res["comparisons"]}
    assert "Seasonal Naive" in model_names
    assert "Random Forest" in model_names
    assert all(c["mae"] >= 0 and c["rmse"] >= 0 and c["wape"] >= 0 for c in res["comparisons"])

    fc = DemandForecasterPipeline.predict_next_7_days(shop_id=999, product_id=999, sales_records=records)
    assert fc["horizon_days"] == 7
    assert len(fc["forecasts"]) == 7
    assert fc["total_7_day_demand"] > 0


def test_price_response_estimation():
    records = _make_synthetic_records(90)
    res = PriceResponseEstimator.train_and_validate(shop_id=999, product_id=999, sales_records=records, mrp=68.0)
    assert res["sufficient_price_variation"] is True
    assert res["distinct_prices"] >= 3
    assert "does not automatically establish causal price elasticity" in res["causal_disclaimer"]

    est = PriceResponseEstimator.estimate_price_promotion_grid(
        shop_id=999,
        product_id=999,
        sales_records=records,
        min_price=58.0,
        max_price=68.0,
        mrp=68.0,
        current_price=64.0,
        num_steps=5,
    )
    assert len(est["scenarios"]) >= 5
    assert all(s["uncertainty_low_daily"] <= s["estimated_daily_demand"] <= s["uncertainty_high_daily"] for s in est["scenarios"])


def test_demand_forecasting_statistical_fallback_limited_and_cold_start():
    # Limited data: 6 daily observations (< 12 threshold)
    limited_records = _make_synthetic_records(6)
    res = DemandForecasterPipeline.train_and_evaluate(
        shop_id=998, product_id=998, sales_records=limited_records
    )
    assert res["is_fallback"] is True
    assert res["selected_model"] == "Statistical Fallback"
    assert len(res["comparisons"]) == 2

    fc = DemandForecasterPipeline.predict_next_7_days(
        shop_id=998, product_id=998, sales_records=limited_records
    )
    assert fc["is_fallback"] is True
    assert fc["horizon_days"] == 7
    assert len(fc["forecasts"]) == 7
    assert fc["total_7_day_demand"] > 0

    # Auto-upgrade once sufficient history (>= 12 days) is supplied
    full_records = _make_synthetic_records(60)
    upgraded = DemandForecasterPipeline.predict_next_7_days(
        shop_id=998, product_id=998, sales_records=full_records
    )
    assert upgraded["is_fallback"] is False
    assert upgraded["selected_model"] in {"Seasonal Naive", "Random Forest", "XGBoost"}

    # Cold start: 0 observations using category prior
    cold_fc = DemandForecasterPipeline.predict_next_7_days(
        shop_id=997,
        product_id=997,
        sales_records=[],
        prior_daily_demand=12.0,
        prior_price=60.0,
        prior_source="'Dairy' category shop average",
    )
    assert cold_fc["is_fallback"] is True
    assert cold_fc["selected_model"] == "Statistical Fallback"
    assert cold_fc["total_7_day_demand"] == 84.0


def test_price_response_statistical_fallback_constant_price_and_sparse():
    start = date(2026, 2, 1)
    constant_price_records = [
        SimpleNamespace(
            sale_date=start + timedelta(days=i),
            selling_price=60.0,
            quantity_sold=20 + (i % 3),
            promotion="None",
            discount_pct=0.0,
        )
        for i in range(15)
    ]

    est = PriceResponseEstimator.estimate_price_promotion_grid(
        shop_id=996,
        product_id=996,
        sales_records=constant_price_records,
        min_price=50.0,
        max_price=70.0,
        mrp=70.0,
        current_price=60.0,
        num_steps=5,
    )
    assert est["is_fallback"] is True
    assert est["selected_model"] == "Statistical Fallback"
    assert est["sufficient_price_variation"] is False
    assert len(est["scenarios"]) >= 5

    no_promo = sorted(
        [s for s in est["scenarios"] if s["promotion_type"] == "No Promotion"],
        key=lambda s: s["candidate_price"],
    )
    assert no_promo[0]["estimated_daily_demand"] > no_promo[-1]["estimated_daily_demand"]
    assert all(
        s["uncertainty_low_daily"] <= s["estimated_daily_demand"] <= s["uncertainty_high_daily"]
        for s in est["scenarios"]
    )


def test_scenario_evaluator_inventory_cap_gross_profit_and_feasibility():
    records = _make_synthetic_records(90)
    # Tight stock cap (120 units over 7 days) so demand > stock triggers inventory_capped=True
    c_input = ConstraintInput(
        cost_price=48.0,
        mrp=68.0,
        max_discount_pct=20.0,
        min_margin_pct=15.0,
        max_price_change_pct=20.0,
        current_price=64.0,
        available_stock=120,
    )
    res = ScenarioEvaluator.evaluate_product_scenarios(
        shop_id=999,
        product_id=999,
        sales_records=records,
        constraint_input=c_input,
        num_steps=5,
        horizon_days=7,
    )
    assert res["constraints_valid"] is True
    assert len(res["scenarios"]) >= 5
    for s in res["scenarios"]:
        assert s["fulfilled_demand"] <= 120.0
        assert s["fulfilled_demand"] == min(s["raw_predicted_demand"], 120.0)
        assert s["inventory_capped"] == (s["raw_predicted_demand"] > 120.0)
        expected_rev = round(s["candidate_price"] * s["fulfilled_demand"], 2)
        expected_profit = round((s["candidate_price"] - 48.0) * s["fulfilled_demand"], 2)
        assert s["estimated_7d_revenue"] == expected_rev
        assert s["estimated_7d_gross_profit"] == expected_profit
        assert s["is_feasible"] is True

    # Conflicting constraint test (min_margin 80% makes min allowed price > MRP)
    bad_input = ConstraintInput(
        cost_price=50.0,
        mrp=68.0,
        max_discount_pct=15.0,
        min_margin_pct=80.0,
        max_price_change_pct=20.0,
        current_price=64.0,
        available_stock=120,
    )
    bad_res = ScenarioEvaluator.evaluate_product_scenarios(
        shop_id=999,
        product_id=999,
        sales_records=records,
        constraint_input=bad_input,
    )
    assert bad_res["constraints_valid"] is False
    assert len(bad_res["conflict_reasons"]) >= 1
    assert bad_res["scenarios"] == []


def test_feasible_scenario_filtering_and_rejection_reasons():
    records = _make_synthetic_records(90)
    # Tight max_discount_pct (10%) & min_margin_pct (25%) over [48, 68] leaves prices
    # below ~64 infeasible while prices between 64 and 68 remain feasible.
    c_input = ConstraintInput(
        cost_price=48.0,
        mrp=68.0,
        max_discount_pct=10.0,
        min_margin_pct=25.0,
        max_price_change_pct=30.0,
        current_price=64.0,
        available_stock=500,
    )
    res = ScenarioEvaluator.evaluate_product_scenarios(
        shop_id=999,
        product_id=999,
        sales_records=records,
        constraint_input=c_input,
        num_steps=5,
        horizon_days=7,
        include_infeasible_audit=True,
    )
    assert res["constraints_valid"] is True
    summary = res["filter_summary"]
    assert summary["feasible_count"] > 0
    assert summary["rejected_count"] > 0
    assert summary["total_evaluated"] == summary["feasible_count"] + summary["rejected_count"]
    assert len(summary["rejection_breakdown"]) >= 1
    assert all(s["is_feasible"] is True for s in res["feasible_scenarios"])
    assert all(s["is_feasible"] is False and len(s["constraint_notes"]) >= 1 for s in res["infeasible_scenarios"])

    # Zero-stock check marks scenarios infeasible with Zero Inventory rule
    zero_stock_check = ScenarioEvaluator.check_scenario_feasibility(
        candidate_price=64.0,
        discount_pct=5.9,
        cost_price=48.0,
        mrp=68.0,
        max_discount_pct=15.0,
        min_margin_pct=15.0,
        max_price_change_pct=20.0,
        current_price=64.0,
        available_stock=0,
        promotion_type="Percentage Discount",
    )
    assert zero_stock_check["is_feasible"] is False
    assert "Zero Inventory" in zero_stock_check["violated_rules"]


def test_optimizer_scenario_comparison_response():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base
    import app.models  # noqa: F401
    from app.models.user import User
    from app.models.shop import Shop
    from app.models.product import Product
    from app.models.sales import SalesRecord
    from app.models.constraint import ProductConstraint
    from app.ml.optimizer import ScenarioOptimizer

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        user = User(name="Tester", email="t@example.com", password_hash="x")
        db.add(user)
        db.flush()
        shop = Shop(user_id=user.user_id, shop_name="Test Shop")
        db.add(shop)
        db.flush()
        product = Product(
            shop_id=shop.shop_id,
            external_code="SKU1",
            product_name="Test Milk",
            category="Dairy",
            data_sufficiency_status="ML READY",
            current_price=64.0,
        )
        db.add(product)
        db.flush()
        db.add(ProductConstraint(
            product_id=product.product_id,
            cost_price=48.0,
            mrp=68.0,
            max_discount_pct=15.0,
            min_margin_pct=20.0,
            max_price_change_pct=20.0,
            available_stock=400,
        ))
        for rec in _make_synthetic_records(45):
            db.add(SalesRecord(
                product_id=product.product_id,
                sale_date=rec.sale_date,
                selling_price=rec.selling_price,
                quantity_sold=rec.quantity_sold,
                promotion=rec.promotion,
                discount_pct=rec.discount_pct,
            ))
        db.commit()

        res = ScenarioOptimizer.generate_recommendations(db, product.product_id, model_preference="auto")
        assert res.recommended_scenario is not None
        assert res.recommended_scenario.rank == 1
        assert res.baseline_scenario is not None
        assert abs(res.baseline_scenario.candidate_price - 64.0) < 0.02
        assert res.baseline_scenario.promotion_type == "No Promotion"
        assert 1 <= len(res.scenarios) <= 5
        assert res.filter_summary.feasible_count >= len(res.scenarios)
        assert res.filter_summary.rejected_count == len(res.rejected_scenarios)
        # Ranked strictly descending by estimated gross profit
        profits = [s.estimated_profit for s in res.scenarios]
        assert profits == sorted(profits, reverse=True)
    finally:
        db.close()
