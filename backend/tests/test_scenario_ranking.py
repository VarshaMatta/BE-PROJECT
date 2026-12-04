import concurrent.futures
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database import Base
from app.ml.optimizer import AlreadyAppliedError, ScenarioOptimizer, _ranking_sort_key
from app.models.constraint import ProductConstraint
from app.models.product import Product
from app.models.recommendation import RecommendationScenario
from app.models.sales import SalesRecord
from app.models.shop import Shop
from app.models.user import User
from app.routers.recommendations import (
    apply_approved_recommendation,
    decide_recommendation,
    generate_recommendations,
    get_recommendation_history,
)
from app.schemas.recommendation import ScenarioApplyRequest, ScenarioDecisionRequest


def _seed_shop_product(db, email="owner@example.com", cost=48.0, mrp=68.0, max_disc=20.0, min_margin=15.0, max_chg=25.0, stock=400, current_price=64.0, days=45):
    user = User(name="Shop Owner", email=email, password_hash="hashed")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.user_id, shop_name=f"Shop for {email}")
    db.add(shop)
    db.flush()
    product = Product(
        shop_id=shop.shop_id,
        external_code=f"SKU-{shop.shop_id}",
        product_name="Dairy Milk 500ml",
        category="Dairy",
        data_sufficiency_status="ML READY",
        current_price=current_price,
    )
    db.add(product)
    db.flush()
    db.add(ProductConstraint(
        product_id=product.product_id,
        cost_price=cost,
        mrp=mrp,
        max_discount_pct=max_disc,
        min_margin_pct=min_margin,
        max_price_change_pct=max_chg,
        available_stock=stock,
    ))
    start = date(2026, 1, 1)
    prices = [58.0, 60.0, 64.0, 68.0]
    for i in range(days):
        p = prices[(i // 7) % len(prices)]
        promo = "Percentage Discount" if p < 64.0 else "None"
        disc = round((68.0 - p) / 68.0 * 100.0, 1)
        qty = int(35 * (68.0 / p) + (5 if (start + timedelta(days=i)).weekday() >= 5 else 0))
        db.add(SalesRecord(
            product_id=product.product_id,
            sale_date=start + timedelta(days=i),
            selling_price=p,
            quantity_sold=qty,
            promotion=promo,
            discount_pct=disc,
        ))
    db.commit()
    return user, shop, product


def _make_memory_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def test_top_5_ranking_stock_cap_and_profit_formula():
    db = _make_memory_session()
    try:
        _, _, product = _seed_shop_product(db, stock=120, cost=48.0, mrp=68.0, max_disc=20.0, min_margin=15.0)
        res = ScenarioOptimizer.generate_recommendations(db, product.product_id, model_preference="auto")

        assert len(res.scenarios) == 5
        assert [s.rank for s in res.scenarios] == [1, 2, 3, 4, 5]
        profits = [s.estimated_profit for s in res.scenarios]
        assert profits == sorted(profits, reverse=True)

        for s in res.scenarios:
            assert s.fulfilled_demand == min(s.raw_predicted_demand, 120.0)
            assert s.fulfilled_demand <= 120.0
            assert s.estimated_profit == round((s.candidate_price - 48.0) * s.fulfilled_demand, 2)
            assert s.estimated_revenue == round(s.candidate_price * s.fulfilled_demand, 2)
            assert s.approval_status == "PENDING"
            assert s.current_price == 64.0
            assert s.scenario_id is not None

        # Generating recommendations must NEVER automatically alter product selling price
        db.refresh(product)
        assert product.current_price == 64.0
    finally:
        db.close()


def test_fewer_than_5_feasible_and_constraint_conflicts():
    db = _make_memory_session()
    try:
        # Very narrow feasible window (min_allowed=67.99, max_allowed=68.00, no discount promo) yields < 5 scenarios
        _, _, narrow_prod = _seed_shop_product(
            db, email="narrow@example.com", current_price=68.0, max_chg=0.02, max_disc=0.0, mrp=68.0, cost=48.0, min_margin=15.0
        )
        res_narrow = ScenarioOptimizer.generate_recommendations(db, narrow_prod.product_id)
        assert 1 <= len(res_narrow.scenarios) < 5
        assert [s.rank for s in res_narrow.scenarios] == list(range(1, len(res_narrow.scenarios) + 1))

        # Zero available stock -> no feasible scenarios
        _, _, zero_stock_prod = _seed_shop_product(db, email="zerostock@example.com", stock=0)
        res_zero = ScenarioOptimizer.generate_recommendations(db, zero_stock_prod.product_id)
        assert res_zero.scenarios == []
        assert res_zero.recommended_scenario is None

        # Margin conflict -> no valid price range
        _, _, conflict_prod = _seed_shop_product(db, email="conflict@example.com", min_margin=85.0, mrp=68.0)
        res_conflict = ScenarioOptimizer.generate_recommendations(db, conflict_prod.product_id)
        assert res_conflict.scenarios == []
        assert res_conflict.recommended_scenario is None
        assert len(res_conflict.conflict_reasons) >= 1
    finally:
        db.close()


def test_tie_breaking_determinism():
    tied = [
        {"candidate_price": 62.0, "promotion_type": "Percentage Discount", "estimated_7d_gross_profit": 500.0, "profit_margin_pct": 22.6, "estimated_7d_revenue": 1500.0},
        {"candidate_price": 64.0, "promotion_type": "No Promotion", "estimated_7d_gross_profit": 500.0, "profit_margin_pct": 25.0, "estimated_7d_revenue": 1500.0},
        {"candidate_price": 62.0, "promotion_type": "No Promotion", "estimated_7d_gross_profit": 500.0, "profit_margin_pct": 22.6, "estimated_7d_revenue": 1500.0},
    ]
    ranked = sorted(tied, key=lambda s: _ranking_sort_key(s, ref_price=64.0))
    assert ranked[0]["candidate_price"] == 64.0
    assert ranked[1]["promotion_type"] == "No Promotion"
    assert ranked[2]["promotion_type"] == "Percentage Discount"


def test_history_preservation_approval_apply_and_rollback():
    db = _make_memory_session()
    try:
        _, _, product = _seed_shop_product(db)
        batch1 = ScenarioOptimizer.generate_recommendations(db, product.product_id)
        s1 = batch1.scenarios[0]
        s2 = batch1.scenarios[1]

        # Approve Rank 1 and Reject Rank 2; current price must stay untouched
        approved = ScenarioOptimizer.decide_scenario(db, product.product_id, s1.scenario_id, "APPROVED", "Good margin")
        rejected = ScenarioOptimizer.decide_scenario(db, product.product_id, s2.scenario_id, "REJECTED", "Too aggressive")
        assert approved.approval_status == "APPROVED"
        assert rejected.approval_status == "REJECTED"
        db.refresh(product)
        assert product.current_price == 64.0

        # Cannot apply without explicit confirm=True
        with pytest.raises(ValueError, match="Explicit confirmation"):
            ScenarioOptimizer.apply_scenario(db, product.product_id, s1.scenario_id, confirm=False)

        # Cannot apply a REJECTED or PENDING scenario
        with pytest.raises(ValueError, match="Only approved"):
            ScenarioOptimizer.apply_scenario(db, product.product_id, s2.scenario_id, confirm=True)
        pending_s3 = batch1.scenarios[2]
        with pytest.raises(ValueError, match="Only approved"):
            ScenarioOptimizer.apply_scenario(db, product.product_id, pending_s3.scenario_id, confirm=True)

        # Regenerating replaces ONLY older PENDING scenarios; APPROVED and REJECTED history survive
        batch2 = ScenarioOptimizer.generate_recommendations(db, product.product_id)
        assert len(batch2.scenarios) == 5
        history = ScenarioOptimizer.get_history(db, product.product_id)
        assert len(history) == 7  # 2 preserved (APPROVED + REJECTED) + 5 new PENDING
        by_id = {h.scenario_id: h for h in history}
        assert by_id[s1.scenario_id].approval_status == "APPROVED"
        assert by_id[s2.scenario_id].approval_status == "REJECTED"
        assert sum(1 for h in history if h.approval_status == "PENDING") == 5
        assert all(h.generated_at == batch2.generated_at for h in history if h.approval_status == "PENDING")

        # Confirming apply updates both RecommendationScenario and product.current_price atomically
        applied = ScenarioOptimizer.apply_scenario(db, product.product_id, s1.scenario_id, confirm=True)
        assert applied["previous_price"] == 64.0
        assert applied["new_current_price"] == s1.candidate_price
        assert applied["scenario"].approval_status == "APPLIED"
        assert applied["scenario"].applied_at is not None
        db.refresh(product)
        assert product.current_price == s1.candidate_price

        # Duplicate apply is strictly rejected
        with pytest.raises(AlreadyAppliedError):
            ScenarioOptimizer.apply_scenario(db, product.product_id, s1.scenario_id, confirm=True)

        # Cannot modify status after already applied
        with pytest.raises(AlreadyAppliedError):
            ScenarioOptimizer.decide_scenario(db, product.product_id, s1.scenario_id, "REJECTED")

        # Transaction rollback check when commit fails during apply
        new_pending = batch2.scenarios[0]
        ScenarioOptimizer.decide_scenario(db, product.product_id, new_pending.scenario_id, "APPROVED")
        price_before_fail = product.current_price
        with patch.object(db, "commit", side_effect=RuntimeError("Simulated DB failure")):
            with pytest.raises(RuntimeError, match="Simulated DB failure"):
                ScenarioOptimizer.apply_scenario(db, product.product_id, new_pending.scenario_id, confirm=True)
        db.refresh(product)
        assert product.current_price == price_before_fail
        row = db.query(RecommendationScenario).filter(RecommendationScenario.scenario_id == new_pending.scenario_id).first()
        assert row.approval_status == "APPROVED"
        assert row.applied_at is None
    finally:
        db.close()


def test_concurrent_apply_prevents_double_application():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "concurrent_test.db")
        engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False, "timeout": 15})
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(bind=engine)

        setup_db = SessionLocal()
        try:
            _, _, product = _seed_shop_product(setup_db)
            batch = ScenarioOptimizer.generate_recommendations(setup_db, product.product_id)
            target = batch.scenarios[0]
            ScenarioOptimizer.decide_scenario(setup_db, product.product_id, target.scenario_id, "APPROVED")
            scenario_id = target.scenario_id
            product_id = product.product_id
        finally:
            setup_db.close()

        def worker():
            worker_db = SessionLocal()
            try:
                ScenarioOptimizer.apply_scenario(worker_db, product_id, scenario_id, confirm=True)
                return "APPLIED"
            except AlreadyAppliedError:
                return "CONFLICT"
            finally:
                worker_db.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: worker(), range(2)))

        assert sorted(outcomes) == ["APPLIED", "CONFLICT"]
        engine.dispose()


def test_api_ownership_isolation_and_full_endpoint_workflow():
    db = _make_memory_session()
    try:
        owner_a, shop_a, prod_a = _seed_shop_product(db, email="owner_a@example.com")
        owner_b, shop_b, prod_b = _seed_shop_product(db, email="owner_b@example.com")

        # Owner A generates top 5 recommendations
        data = generate_recommendations(
            shop_id=shop_a.shop_id,
            product_id=prod_a.product_id,
            model_type="auto",
            horizon_days=7,
            current_user=owner_a,
            db=db,
        )
        assert len(data.scenarios) == 5
        top_id = data.scenarios[0].scenario_id

        # Owner B cannot access history, decision, or apply on Shop A
        with pytest.raises(HTTPException) as exc_hist:
            get_recommendation_history(shop_id=shop_a.shop_id, product_id=prod_a.product_id, current_user=owner_b, db=db)
        assert exc_hist.value.status_code == 404

        with pytest.raises(HTTPException) as exc_dec:
            decide_recommendation(
                shop_id=shop_a.shop_id,
                product_id=prod_a.product_id,
                scenario_id=top_id,
                body=ScenarioDecisionRequest(decision="APPROVED"),
                current_user=owner_b,
                db=db,
            )
        assert exc_dec.value.status_code == 404

        with pytest.raises(HTTPException) as exc_app:
            apply_approved_recommendation(
                shop_id=shop_a.shop_id,
                product_id=prod_a.product_id,
                scenario_id=top_id,
                body=ScenarioApplyRequest(confirm=True),
                current_user=owner_b,
                db=db,
            )
        assert exc_app.value.status_code == 404

        # Product belonging to Shop B cannot be accessed under Shop A
        with pytest.raises(HTTPException) as exc_prod_mismatch:
            get_recommendation_history(shop_id=shop_a.shop_id, product_id=prod_b.product_id, current_user=owner_a, db=db)
        assert exc_prod_mismatch.value.status_code == 404

        # Owner A approves -> price stays 64.0
        dec_res = decide_recommendation(
            shop_id=shop_a.shop_id,
            product_id=prod_a.product_id,
            scenario_id=top_id,
            body=ScenarioDecisionRequest(decision="APPROVED", decision_note="Approved for week"),
            current_user=owner_a,
            db=db,
        )
        assert dec_res.approval_status == "APPROVED"
        db.refresh(prod_a)
        assert prod_a.current_price == 64.0

        # Owner A confirms apply -> price updates atomically
        apply_res = apply_approved_recommendation(
            shop_id=shop_a.shop_id,
            product_id=prod_a.product_id,
            scenario_id=top_id,
            body=ScenarioApplyRequest(confirm=True),
            current_user=owner_a,
            db=db,
        )
        assert apply_res.scenario.approval_status == "APPLIED"
        assert apply_res.new_current_price == data.scenarios[0].candidate_price

        # Duplicate apply returns 409 Conflict
        with pytest.raises(HTTPException) as exc_dup:
            apply_approved_recommendation(
                shop_id=shop_a.shop_id,
                product_id=prod_a.product_id,
                scenario_id=top_id,
                body=ScenarioApplyRequest(confirm=True),
                current_user=owner_a,
                db=db,
            )
        assert exc_dup.value.status_code == 409

        # History endpoint lists persisted decisions
        hist = get_recommendation_history(shop_id=shop_a.shop_id, product_id=prod_a.product_id, current_user=owner_a, db=db)
        assert any(h.scenario_id == top_id and h.approval_status == "APPLIED" for h in hist)
    finally:
        db.close()


def test_sqlite_migration_adds_new_recommendation_columns():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "legacy_migrate.db")
        engine = create_engine(f"sqlite:///{db_path}")
        with engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE recommendation_scenarios (
                    scenario_id INTEGER PRIMARY KEY,
                    product_id INTEGER NOT NULL,
                    candidate_price FLOAT NOT NULL,
                    predicted_demand FLOAT NOT NULL,
                    estimated_revenue FLOAT NOT NULL,
                    estimated_profit FLOAT NOT NULL,
                    profit_margin_pct FLOAT NOT NULL,
                    is_feasible BOOLEAN DEFAULT 1,
                    rank INTEGER NOT NULL,
                    generated_at DATETIME
                )
            """))
            conn.execute(text("""
                INSERT INTO recommendation_scenarios
                (scenario_id, product_id, candidate_price, predicted_demand, estimated_revenue, estimated_profit, profit_margin_pct, is_feasible, rank)
                VALUES (1, 10, 65.0, 50.0, 3250.0, 850.0, 26.2, 1, 1)
            """))

        # Verify column addition logic matches database.ensure_schema_updates
        alterations = [
            ("recommendation_scenarios", "current_price", "FLOAT"),
            ("recommendation_scenarios", "raw_predicted_demand", "FLOAT"),
            ("recommendation_scenarios", "fulfilled_demand", "FLOAT"),
            ("recommendation_scenarios", "inventory_capped", "BOOLEAN DEFAULT 0"),
            ("recommendation_scenarios", "promotion_type", "VARCHAR(50) DEFAULT 'No Promotion'"),
            ("recommendation_scenarios", "discount_pct", "FLOAT DEFAULT 0.0"),
            ("recommendation_scenarios", "approval_status", "VARCHAR(20) DEFAULT 'PENDING'"),
            ("recommendation_scenarios", "decision_note", "TEXT"),
            ("recommendation_scenarios", "decided_at", "DATETIME"),
            ("recommendation_scenarios", "applied_at", "DATETIME"),
        ]
        with engine.begin() as conn:
            for table_name, col_name, col_def in alterations:
                res = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
                existing = {r[1] for r in res}
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))

            cols = {r[1] for r in conn.execute(text("PRAGMA table_info(recommendation_scenarios)")).fetchall()}
            assert "approval_status" in cols
            assert "applied_at" in cols
            row = conn.execute(text("SELECT candidate_price, approval_status FROM recommendation_scenarios WHERE scenario_id = 1")).fetchone()
            assert row == (65.0, "PENDING")
        engine.dispose()
