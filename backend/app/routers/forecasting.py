from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.shop import Shop
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.ml_model import TrainedModelRecord
from app.ml.demand_forecaster import DemandForecasterPipeline
from app.services.product_analysis_service import ProductAnalysisService
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/shops/{shop_id}/products/{product_id}/forecasting", tags=["Module 3: Demand Forecasting"])

def check_shop_product_access(shop_id: int, product_id: int, current_user: User, db: Session) -> Product:
    shop = db.query(Shop).filter(Shop.shop_id == shop_id, Shop.user_id == current_user.user_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found or access denied.")
    product = db.query(Product).filter(Product.product_id == product_id, Product.shop_id == shop_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return product

@router.post("/train")
def train_demand_forecasting(
    shop_id: int,
    product_id: int,
    preferred_model: Optional[str] = Query(None, description="Optional: Seasonal Naive, Random Forest, XGBoost, Statistical Fallback"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = check_shop_product_access(shop_id, product_id, current_user, db)
    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
    prior_qty, prior_price, prior_source = (
        ProductAnalysisService.resolve_cold_start_prior(db, shop_id, product)
        if not records
        else (1.0, float(product.current_price or 0.0), "product_history")
    )

    try:
        result = DemandForecasterPipeline.train_and_evaluate(
            shop_id=shop_id,
            product_id=product_id,
            sales_records=records,
            preferred_model=preferred_model,
            prior_daily_demand=prior_qty,
            prior_price=prior_price,
            prior_source=prior_source,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Persist model evaluation comparison records in DB
    db.query(TrainedModelRecord).filter(
        TrainedModelRecord.product_id == product_id,
        TrainedModelRecord.task_type == "demand_forecasting"
    ).delete()

    for comp in result["comparisons"]:
        rec = TrainedModelRecord(
            product_id=product_id,
            task_type="demand_forecasting",
            model_name=comp["model_name"],
            is_selected=comp["is_selected"],
            mae=comp["mae"],
            rmse=comp["rmse"],
            wape=comp["wape"],
            train_rows=result["train_rows"],
            test_rows=result["test_rows"],
            artifact_path=result["artifact_path"] if comp["is_selected"] else None,
            notes=result["split_summary"]
        )
        db.add(rec)
    if not result["comparisons"] and result.get("is_fallback"):
        db.add(TrainedModelRecord(
            product_id=product_id,
            task_type="demand_forecasting",
            model_name=result["selected_model"],
            is_selected=True,
            mae=None,
            rmse=None,
            wape=None,
            train_rows=result["train_rows"],
            test_rows=result["test_rows"],
            artifact_path=result["artifact_path"],
            notes=result.get("fallback_reason") or result["split_summary"],
        ))
    db.commit()

    return {
        "product_id": product.product_id,
        "product_name": product.product_name,
        "data_sufficiency_status": product.data_sufficiency_status,
        **result
    }

@router.get("/predict")
def predict_next_7_days(
    shop_id: int,
    product_id: int,
    planned_price: Optional[float] = Query(None, gt=0),
    planned_discount_pct: float = Query(0.0, ge=0.0, le=100.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = check_shop_product_access(shop_id, product_id, current_user, db)
    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
    prior_qty, prior_price, prior_source = (
        ProductAnalysisService.resolve_cold_start_prior(db, shop_id, product)
        if not records
        else (1.0, float(product.current_price or 0.0), "product_history")
    )

    try:
        forecast = DemandForecasterPipeline.predict_next_7_days(
            shop_id=shop_id,
            product_id=product_id,
            sales_records=records,
            planned_price=planned_price or (product.current_price if product.current_price > 0 else None),
            planned_discount_pct=planned_discount_pct,
            prior_daily_demand=prior_qty,
            prior_price=prior_price,
            prior_source=prior_source,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    effective_price = product.current_price if product.current_price and product.current_price > 0 else prior_price
    return {
        "product_id": product.product_id,
        "product_name": product.product_name,
        "current_price": effective_price,
        "data_sufficiency_status": product.data_sufficiency_status,
        **forecast
    }
