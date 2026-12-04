from typing import Optional
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.shop import Shop
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.models.ml_model import TrainedModelRecord
from app.constraint_engine.evaluator import ConstraintEngine
from app.schemas.constraint import ConstraintInput
from app.ml.price_response import PriceResponseEstimator
from app.ml.scenario_evaluator import ScenarioEvaluator
from app.services.product_analysis_service import ProductAnalysisService
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/shops/{shop_id}/products/{product_id}/price-response", tags=["Module 4: Price-Response Estimation"])

class PriceResponseEstimateRequest(BaseModel):
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    num_steps: int = 7
    preferred_model: Optional[str] = None
    audit_full_range: bool = True

def check_shop_product_access(shop_id: int, product_id: int, current_user: User, db: Session) -> Product:
    shop = db.query(Shop).filter(Shop.shop_id == shop_id, Shop.user_id == current_user.user_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found or access denied.")
    product = db.query(Product).filter(Product.product_id == product_id, Product.shop_id == shop_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return product

@router.post("/train")
def train_price_response(
    shop_id: int,
    product_id: int,
    preferred_model: Optional[str] = Query(None, description="Random Forest, XGBoost, or Statistical Fallback"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = check_shop_product_access(shop_id, product_id, current_user, db)
    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
    constraint = db.query(ProductConstraint).filter(ProductConstraint.product_id == product_id).first()
    mrp = constraint.mrp if constraint else (product.current_price * 1.15 if product.current_price > 0 else 100.0)
    prior_qty, prior_price, prior_source = (
        ProductAnalysisService.resolve_cold_start_prior(db, shop_id, product)
        if not records
        else (1.0, float(product.current_price or 0.0), "product_history")
    )

    try:
        res = PriceResponseEstimator.train_and_validate(
            shop_id=shop_id,
            product_id=product_id,
            sales_records=records,
            mrp=mrp,
            preferred_model=preferred_model,
            prior_daily_demand=prior_qty,
            prior_price=prior_price,
            prior_source=prior_source,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    db.query(TrainedModelRecord).filter(
        TrainedModelRecord.product_id == product_id,
        TrainedModelRecord.task_type == "price_response"
    ).delete()

    for comp in res["comparisons"]:
        rec = TrainedModelRecord(
            product_id=product_id,
            task_type="price_response",
            model_name=comp["model_name"],
            is_selected=comp["is_selected"],
            mae=comp["mae"],
            rmse=comp["rmse"],
            wape=comp["wape"],
            train_rows=res["train_rows"],
            test_rows=res["test_rows"],
            distinct_prices=res["distinct_prices"],
            artifact_path=res["artifact_path"] if comp["is_selected"] else None,
            notes="Insufficient price variation" if not res["sufficient_price_variation"] else "Sufficient price variation"
        )
        db.add(rec)
    if not res["comparisons"] and res.get("is_fallback"):
        db.add(TrainedModelRecord(
            product_id=product_id,
            task_type="price_response",
            model_name=res["selected_model"],
            is_selected=True,
            mae=None,
            rmse=None,
            wape=None,
            train_rows=res["train_rows"],
            test_rows=res["test_rows"],
            distinct_prices=res["distinct_prices"],
            artifact_path=res["artifact_path"],
            notes=res.get("fallback_reason") or "Statistical Fallback",
        ))
    db.commit()

    return {
        "product_id": product.product_id,
        "product_name": product.product_name,
        "data_sufficiency_status": product.data_sufficiency_status,
        **res
    }

@router.post("/estimate")
def estimate_price_response(
    shop_id: int,
    product_id: int,
    body: Optional[PriceResponseEstimateRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = check_shop_product_access(shop_id, product_id, current_user, db)
    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
    constraint = db.query(ProductConstraint).filter(ProductConstraint.product_id == product_id).first()

    curr_p = product.current_price if product.current_price > 0 else 50.0
    cost = constraint.cost_price if constraint else round(curr_p * 0.75, 2)
    mrp = constraint.mrp if constraint else round(curr_p * 1.15, 2)
    max_disc = constraint.max_discount_pct if constraint else 15.0
    min_margin = constraint.min_margin_pct if constraint else 10.0
    max_chg = constraint.max_price_change_pct if (constraint and constraint.max_price_change_pct is not None) else 20.0
    stock = constraint.available_stock if constraint else 100
    prior_qty, prior_price, prior_source = (
        ProductAnalysisService.resolve_cold_start_prior(db, shop_id, product)
        if not records
        else (1.0, float(curr_p), "product_history")
    )

    # Determine feasible bounds from Module 5 Constraint Engine if not overridden
    min_p = body.min_price if body and body.min_price else None
    max_p = body.max_price if body and body.max_price else None
    if min_p is None or max_p is None:
        c_eval = ConstraintEngine.evaluate(ConstraintInput(
            cost_price=cost,
            mrp=mrp,
            max_discount_pct=max_disc,
            min_margin_pct=min_margin,
            max_price_change_pct=max_chg,
            current_price=curr_p,
            available_stock=stock
        ))
        if c_eval.is_valid:
            min_p = min_p or c_eval.min_allowed_price
            max_p = max_p or c_eval.max_allowed_price
        else:
            min_p = min_p or cost
            max_p = max_p or mrp

    audit_prices = None
    if (body is None or body.audit_full_range) and mrp > cost:
        audit_prices = [round(float(p), 2) for p in np.linspace(cost, mrp, 5)]
        if curr_p > 0:
            audit_prices.append(round(float(curr_p), 2))

    try:
        res = PriceResponseEstimator.estimate_price_promotion_grid(
            shop_id=shop_id,
            product_id=product_id,
            sales_records=records,
            min_price=min_p,
            max_price=max_p,
            mrp=mrp,
            current_price=curr_p,
            num_steps=body.num_steps if body else 7,
            preferred_model=(body.preferred_model or None) if body else None,
            prior_daily_demand=prior_qty,
            prior_price=prior_price,
            prior_source=prior_source,
            extra_prices=audit_prices,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    evaluated = ScenarioEvaluator.enrich_grid_scenarios(
        raw_scenarios=res["scenarios"],
        cost_price=cost,
        mrp=mrp,
        max_discount_pct=max_disc,
        min_margin_pct=min_margin,
        max_price_change_pct=max_chg,
        current_price=curr_p,
        available_stock=stock,
        horizon_days=7,
    )
    filtered = ScenarioEvaluator.filter_feasible_scenarios(evaluated)
    res["scenarios"] = filtered["feasible"]
    res["rejected_scenarios"] = filtered["rejected"]
    res["filter_summary"] = filtered["summary"]

    return {
        "product_id": product.product_id,
        "product_name": product.product_name,
        "current_price": curr_p,
        "cost_price": cost,
        "mrp": mrp,
        "available_stock": stock,
        "range_min_price": min_p,
        "range_max_price": max_p,
        **res
    }
