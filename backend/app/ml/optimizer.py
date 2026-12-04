from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.models.recommendation import RecommendationScenario
from app.schemas.constraint import ConstraintInput
from app.ml.scenario_evaluator import ScenarioEvaluator
from app.services.product_analysis_service import ProductAnalysisService
from app.schemas.recommendation import RecommendationResponse, ScenarioOut

MAX_TOP_RECOMMENDATIONS = 5


class AlreadyAppliedError(Exception):
    """Raised when attempting to apply a recommendation that has already been applied."""


def _normalize_model_preference(model_preference: str) -> str | None:
    pref = (model_preference or "").strip()
    mapping = {
        "": None,
        "auto": None,
        "sklearn": None,
        "rf": "Random Forest",
        "Random Forest": "Random Forest",
        "xgboost": "XGBoost",
        "XGBoost": "XGBoost",
        "fallback": "Statistical Fallback",
        "Statistical Fallback": "Statistical Fallback",
    }
    return mapping.get(pref, pref)


def _ranking_sort_key(s: Dict[str, Any], ref_price: float) -> tuple:
    """
    Deterministic descending gross-profit ranking key with consistent tie-breaking:
      1. Higher 7-day gross profit
      2. Higher profit margin %
      3. Higher 7-day revenue
      4. No Promotion preferred over Percentage Discount on identical outcomes
      5. Smaller change from current selling price
      6. Higher candidate price
    """
    profit = float(s["estimated_7d_gross_profit"])
    margin = float(s["profit_margin_pct"])
    revenue = float(s["estimated_7d_revenue"])
    promo_order = 0 if s.get("promotion_type", "No Promotion") == "No Promotion" else 1
    price_dist = abs(float(s["candidate_price"]) - ref_price) if ref_price > 0 else 0.0
    return (-profit, -margin, -revenue, promo_order, price_dist, -float(s["candidate_price"]))


def _orm_to_scenario_out(row: RecommendationScenario) -> ScenarioOut:
    fulfilled = row.fulfilled_demand if row.fulfilled_demand is not None else row.predicted_demand
    raw_pred = row.raw_predicted_demand if row.raw_predicted_demand is not None else row.predicted_demand
    return ScenarioOut(
        scenario_id=row.scenario_id,
        product_id=row.product_id,
        current_price=row.current_price,
        candidate_price=row.candidate_price,
        promotion_type=row.promotion_type or "No Promotion",
        discount_pct=row.discount_pct if row.discount_pct is not None else 0.0,
        raw_predicted_demand=raw_pred,
        fulfilled_demand=fulfilled,
        predicted_demand=fulfilled,
        inventory_capped=bool(row.inventory_capped),
        estimated_revenue=row.estimated_revenue,
        estimated_profit=row.estimated_profit,
        profit_margin_pct=row.profit_margin_pct,
        is_feasible=row.is_feasible,
        rank=row.rank,
        approval_status=row.approval_status or "PENDING",
        decision_note=row.decision_note,
        decided_at=row.decided_at,
        applied_at=row.applied_at,
        generated_at=row.generated_at,
    )


class ScenarioOptimizer:
    @staticmethod
    def generate_recommendations(
        db: Session,
        product_id: int,
        model_preference: str = "auto",
        horizon_days: int = 7,
    ) -> RecommendationResponse:
        product = db.query(Product).filter(Product.product_id == product_id).first()
        if not product:
            raise ValueError(f"Product with ID {product_id} not found.")

        constraint = db.query(ProductConstraint).filter(ProductConstraint.product_id == product_id).first()
        if not constraint:
            cost = round(product.current_price * 0.75, 2) if product.current_price > 0 else 50.0
            mrp = round(product.current_price * 1.15, 2) if product.current_price > 0 else 70.0
            max_disc = 15.0
            min_margin = 10.0
            max_chg = 20.0
            stock = 100
        else:
            cost = constraint.cost_price
            mrp = constraint.mrp
            max_disc = constraint.max_discount_pct
            min_margin = constraint.min_margin_pct
            max_chg = constraint.max_price_change_pct if constraint.max_price_change_pct is not None else 20.0
            stock = constraint.available_stock

        curr_p = product.current_price if product.current_price > 0 else None
        constraint_input = ConstraintInput(
            cost_price=cost,
            mrp=mrp,
            max_discount_pct=max_disc,
            min_margin_pct=min_margin,
            max_price_change_pct=max_chg,
            current_price=curr_p,
            available_stock=stock,
        )

        sales_records = (
            db.query(SalesRecord)
            .filter(SalesRecord.product_id == product_id)
            .order_by(SalesRecord.sale_date.asc())
            .all()
        )
        prior_qty, prior_price, prior_source = (
            ProductAnalysisService.resolve_cold_start_prior(db, product.shop_id, product)
            if not sales_records
            else (1.0, float(product.current_price or 0.0), "product_history")
        )

        eval_bundle = ScenarioEvaluator.evaluate_product_scenarios(
            shop_id=product.shop_id,
            product_id=product_id,
            sales_records=sales_records,
            constraint_input=constraint_input,
            num_steps=10,
            horizon_days=horizon_days,
            preferred_model=_normalize_model_preference(model_preference),
            prior_daily_demand=prior_qty,
            prior_price=prior_price,
            prior_source=prior_source,
            include_infeasible_audit=True,
        )

        if not eval_bundle["constraints_valid"]:
            return RecommendationResponse(
                product_id=product_id,
                product_name=product.product_name,
                data_sufficiency_status=product.data_sufficiency_status,
                current_price=product.current_price,
                cost_price=cost,
                mrp=mrp,
                available_stock=stock,
                horizon_days=horizon_days,
                min_allowed_price=eval_bundle["min_allowed_price"],
                max_allowed_price=eval_bundle["max_allowed_price"],
                baseline_scenario=None,
                recommended_scenario=None,
                scenarios=[],
                model_used=eval_bundle["selected_model"],
                is_fallback=False,
                conflict_reasons=eval_bundle["conflict_reasons"],
                infeasible_scenarios_count=0,
                warnings=eval_bundle["warnings"],
                generated_at=datetime.utcnow(),
            )

        feasible_sorted = sorted(
            eval_bundle["feasible_scenarios"],
            key=lambda s: _ranking_sort_key(s, float(curr_p or 0.0)),
        )
        top_feasible = feasible_sorted[:MAX_TOP_RECOMMENDATIONS]

        now = datetime.utcnow()
        # Preserve approved, rejected, and applied history; only clear prior PENDING batch
        db.query(RecommendationScenario).filter(
            RecommendationScenario.product_id == product_id,
            RecommendationScenario.approval_status == "PENDING",
        ).delete(synchronize_session=False)

        db_rows: List[RecommendationScenario] = []
        for idx, s in enumerate(top_feasible):
            db_row = RecommendationScenario(
                product_id=product_id,
                current_price=float(product.current_price),
                candidate_price=s["candidate_price"],
                raw_predicted_demand=s["raw_predicted_demand"],
                predicted_demand=s["fulfilled_demand"],
                fulfilled_demand=s["fulfilled_demand"],
                inventory_capped=bool(s.get("inventory_capped", False)),
                promotion_type=s.get("promotion_type", "No Promotion"),
                discount_pct=float(s.get("discount_pct", 0.0)),
                estimated_revenue=s["estimated_7d_revenue"],
                estimated_profit=s["estimated_7d_gross_profit"],
                profit_margin_pct=s["profit_margin_pct"],
                is_feasible=True,
                rank=idx + 1,
                approval_status="PENDING",
                generated_at=now,
            )
            db.add(db_row)
            db_rows.append(db_row)

        db.commit()
        for row in db_rows:
            db.refresh(row)

        scenarios_out: List[ScenarioOut] = []
        for idx, (s, db_row) in enumerate(zip(top_feasible, db_rows)):
            scenarios_out.append(ScenarioOut(
                scenario_id=db_row.scenario_id,
                product_id=product_id,
                current_price=float(product.current_price),
                candidate_price=s["candidate_price"],
                promotion_type=s.get("promotion_type", "No Promotion"),
                discount_pct=s.get("discount_pct", 0.0),
                estimated_daily_demand=s.get("estimated_daily_demand"),
                raw_predicted_demand=s.get("raw_predicted_demand"),
                fulfilled_demand=s["fulfilled_demand"],
                predicted_demand=s["fulfilled_demand"],
                inventory_capped=s.get("inventory_capped", False),
                uncertainty_low_7d=s.get("uncertainty_low_7d"),
                uncertainty_high_7d=s.get("uncertainty_high_7d"),
                estimated_revenue=s["estimated_7d_revenue"],
                estimated_profit=s["estimated_7d_gross_profit"],
                profit_margin_pct=s["profit_margin_pct"],
                profit_vs_current=s.get("profit_vs_current"),
                is_feasible=s["is_feasible"],
                constraint_notes=s.get("constraint_notes", []),
                violated_rules=s.get("violated_rules", []),
                rank=idx + 1,
                approval_status=db_row.approval_status,
                decision_note=db_row.decision_note,
                decided_at=db_row.decided_at,
                applied_at=db_row.applied_at,
                generated_at=db_row.generated_at,
            ))

        def _raw_to_audit_out(s: Dict[str, Any], rank_val: int, is_feas: bool) -> ScenarioOut:
            return ScenarioOut(
                scenario_id=None,
                product_id=product_id,
                current_price=float(product.current_price),
                candidate_price=s["candidate_price"],
                promotion_type=s.get("promotion_type", "No Promotion"),
                discount_pct=s.get("discount_pct", 0.0),
                estimated_daily_demand=s.get("estimated_daily_demand"),
                raw_predicted_demand=s.get("raw_predicted_demand"),
                fulfilled_demand=s["fulfilled_demand"],
                predicted_demand=s["fulfilled_demand"],
                inventory_capped=s.get("inventory_capped", False),
                uncertainty_low_7d=s.get("uncertainty_low_7d"),
                uncertainty_high_7d=s.get("uncertainty_high_7d"),
                estimated_revenue=s["estimated_7d_revenue"],
                estimated_profit=s["estimated_7d_gross_profit"],
                profit_margin_pct=s["profit_margin_pct"],
                profit_vs_current=s.get("profit_vs_current"),
                is_feasible=is_feas,
                constraint_notes=s.get("constraint_notes", []),
                violated_rules=s.get("violated_rules", []),
                rank=rank_val,
            )

        rejected_out = [
            _raw_to_audit_out(s, idx + 1, False)
            for idx, s in enumerate(eval_bundle["infeasible_scenarios"])
        ]

        top_recommended = scenarios_out[0] if scenarios_out else None

        baseline_scenario = None
        if curr_p and curr_p > 0:
            for idx, s in enumerate(feasible_sorted):
                if abs(float(s["candidate_price"]) - curr_p) < 0.015 and s.get("promotion_type") == "No Promotion":
                    matching_top = next(
                        (sc for sc in scenarios_out if abs(sc.candidate_price - curr_p) < 0.015 and sc.promotion_type == "No Promotion"),
                        None,
                    )
                    baseline_scenario = matching_top or _raw_to_audit_out(s, idx + 1, True)
                    break
            if baseline_scenario is None:
                for sc in rejected_out:
                    if abs(sc.candidate_price - curr_p) < 0.015 and sc.promotion_type == "No Promotion":
                        baseline_scenario = sc
                        break

        return RecommendationResponse(
            product_id=product_id,
            product_name=product.product_name,
            data_sufficiency_status=product.data_sufficiency_status,
            current_price=product.current_price,
            cost_price=cost,
            mrp=mrp,
            available_stock=stock,
            horizon_days=horizon_days,
            min_allowed_price=eval_bundle["min_allowed_price"],
            max_allowed_price=eval_bundle["max_allowed_price"],
            baseline_scenario=baseline_scenario,
            recommended_scenario=top_recommended,
            scenarios=scenarios_out,
            rejected_scenarios=rejected_out,
            filter_summary=eval_bundle["filter_summary"],
            model_used=eval_bundle["selected_model"],
            is_fallback=eval_bundle.get("is_fallback", False),
            conflict_reasons=[],
            infeasible_scenarios_count=len(rejected_out),
            warnings=eval_bundle.get("warnings", []),
            generated_at=now,
        )

    @staticmethod
    def get_history(db: Session, product_id: int) -> List[ScenarioOut]:
        rows = (
            db.query(RecommendationScenario)
            .filter(RecommendationScenario.product_id == product_id)
            .order_by(RecommendationScenario.generated_at.desc(), RecommendationScenario.rank.asc())
            .all()
        )
        return [_orm_to_scenario_out(r) for r in rows]

    @staticmethod
    def decide_scenario(
        db: Session,
        product_id: int,
        scenario_id: int,
        decision: str,
        decision_note: Optional[str] = None,
    ) -> ScenarioOut:
        """
        Records retailer approval or rejection for a persisted scenario.
        Never automatically alters product.current_price.
        """
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError("Decision must be 'APPROVED' or 'REJECTED'.")

        scenario = (
            db.query(RecommendationScenario)
            .filter(
                RecommendationScenario.scenario_id == scenario_id,
                RecommendationScenario.product_id == product_id,
            )
            .first()
        )
        if not scenario:
            raise LookupError("Recommendation scenario not found for this product.")

        if scenario.approval_status == "APPLIED" or scenario.applied_at is not None:
            raise AlreadyAppliedError("This recommendation has already been applied and cannot be modified.")

        scenario.approval_status = decision
        scenario.decision_note = decision_note.strip() if decision_note else None
        scenario.decided_at = datetime.utcnow()
        db.commit()
        db.refresh(scenario)
        return _orm_to_scenario_out(scenario)

    @staticmethod
    def apply_scenario(
        db: Session,
        product_id: int,
        scenario_id: int,
        confirm: bool,
    ) -> Dict[str, Any]:
        """
        Atomically applies an APPROVED scenario's recommended price to product.current_price
        inside a single database transaction with concurrency-safe duplicate prevention.
        """
        if confirm is not True:
            raise ValueError("Explicit confirmation (confirm=true) is required before applying a recommended price.")

        scenario = (
            db.query(RecommendationScenario)
            .filter(
                RecommendationScenario.scenario_id == scenario_id,
                RecommendationScenario.product_id == product_id,
            )
            .first()
        )
        if not scenario:
            raise LookupError("Recommendation scenario not found for this product.")

        if scenario.approval_status == "APPLIED" or scenario.applied_at is not None:
            raise AlreadyAppliedError("This recommendation has already been applied.")
        if scenario.approval_status != "APPROVED":
            raise ValueError("Only approved recommendations can be applied. Please approve this recommendation first.")

        now = datetime.utcnow()
        try:
            # Conditional atomic update prevents double-application under concurrent requests
            updated_rows = (
                db.query(RecommendationScenario)
                .filter(
                    RecommendationScenario.scenario_id == scenario_id,
                    RecommendationScenario.product_id == product_id,
                    RecommendationScenario.approval_status == "APPROVED",
                    RecommendationScenario.applied_at.is_(None),
                )
                .update(
                    {
                        RecommendationScenario.approval_status: "APPLIED",
                        RecommendationScenario.applied_at: now,
                    },
                    synchronize_session=False,
                )
            )

            if updated_rows != 1:
                db.rollback()
                fresh = (
                    db.query(RecommendationScenario)
                    .filter(
                        RecommendationScenario.scenario_id == scenario_id,
                        RecommendationScenario.product_id == product_id,
                    )
                    .first()
                )
                if fresh and (fresh.approval_status == "APPLIED" or fresh.applied_at is not None):
                    raise AlreadyAppliedError("This recommendation has already been applied.")
                raise ValueError("Only approved recommendations can be applied.")

            product = db.query(Product).filter(Product.product_id == product_id).first()
            if not product:
                db.rollback()
                raise LookupError("Product not found.")

            previous_price = float(product.current_price)
            product.current_price = float(scenario.candidate_price)

            db.commit()
        except Exception:
            db.rollback()
            raise

        db.refresh(scenario)
        db.refresh(product)
        return {
            "scenario": _orm_to_scenario_out(scenario),
            "product_id": product.product_id,
            "previous_price": previous_price,
            "new_current_price": float(product.current_price),
            "message": f"Price updated from ₹{previous_price:.2f} to ₹{product.current_price:.2f}.",
        }
