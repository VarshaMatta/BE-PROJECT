import math
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.shop import Shop
from app.models.product import Product
from app.models.recommendation import RecommendationScenario
from app.schemas.recommendation import (
    PaginatedHistoryResponse,
    RecommendationResponse,
    ScenarioApplyRequest,
    ScenarioApplyResponse,
    ScenarioDecisionRequest,
    ScenarioOut,
)
from app.ml.optimizer import AlreadyAppliedError, ScenarioOptimizer, _orm_to_scenario_out
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/shops/{shop_id}/products/{product_id}/recommendations", tags=["ML Recommendations"])


def check_shop_product_access(shop_id: int, product_id: int, current_user: User, db: Session) -> Product:
    shop = db.query(Shop).filter(Shop.shop_id == shop_id, Shop.user_id == current_user.user_id).first()
    if not shop:
        raise HTTPException(status_code=404, detail="Shop not found or access denied.")
    product = db.query(Product).filter(Product.product_id == product_id, Product.shop_id == shop_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found in this shop.")
    return product


@router.post("/generate", response_model=RecommendationResponse)
def generate_recommendations(
    shop_id: int,
    product_id: int,
    model_type: Optional[str] = Query("auto", description="auto, Random Forest, XGBoost, Statistical Fallback (or sklearn/xgboost)"),
    horizon_days: int = Query(7, ge=1, le=30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_product_access(shop_id, product_id, current_user, db)
    try:
        res = ScenarioOptimizer.generate_recommendations(
            db,
            product_id,
            model_preference=model_type or "auto",
            horizon_days=horizon_days,
        )
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/history", response_model=List[ScenarioOut])
def get_recommendation_history(
    shop_id: int,
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_product_access(shop_id, product_id, current_user, db)
    return ScenarioOptimizer.get_history(db, product_id)


@router.get("/history/paginated", response_model=PaginatedHistoryResponse)
def get_recommendation_history_paginated(
    shop_id: int,
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status_filter: Optional[str] = Query("REVIEWED", description="REVIEWED, ALL, APPROVED, REJECTED, APPLIED, PENDING"),
    sort_by: str = Query("updated_at"),
    sort_dir: str = Query("desc"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_product_access(shop_id, product_id, current_user, db)
    query = db.query(RecommendationScenario).filter(RecommendationScenario.product_id == product_id)

    sf = (status_filter or "REVIEWED").upper()
    if sf == "REVIEWED":
        query = query.filter(RecommendationScenario.approval_status != "PENDING")
    elif sf in {"APPROVED", "REJECTED", "APPLIED", "PENDING"}:
        query = query.filter(RecommendationScenario.approval_status == sf)

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)

    updated_expr = func.coalesce(
        RecommendationScenario.applied_at,
        RecommendationScenario.decided_at,
        RecommendationScenario.generated_at,
    )

    sort_map = {
        "candidate_price": RecommendationScenario.candidate_price,
        "estimated_profit": RecommendationScenario.estimated_profit,
        "estimated_revenue": RecommendationScenario.estimated_revenue,
        "fulfilled_demand": RecommendationScenario.predicted_demand,
        "rank": RecommendationScenario.rank,
        "approval_status": RecommendationScenario.approval_status,
        "updated_at": updated_expr,
    }
    sort_col = sort_map.get(sort_by, RecommendationScenario.generated_at)
    order_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)

    rows = (
        query.order_by(order_expr, RecommendationScenario.decided_at.desc(), RecommendationScenario.rank.asc())
        .offset((safe_page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedHistoryResponse(
        items=[_orm_to_scenario_out(r) for r in rows],
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/{scenario_id}/decision", response_model=ScenarioOut)
def decide_recommendation(
    shop_id: int,
    product_id: int,
    scenario_id: int,
    body: ScenarioDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_product_access(shop_id, product_id, current_user, db)
    try:
        return ScenarioOptimizer.decide_scenario(
            db=db,
            product_id=product_id,
            scenario_id=scenario_id,
            decision=body.decision,
            decision_note=body.decision_note,
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AlreadyAppliedError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{scenario_id}/apply", response_model=ScenarioApplyResponse)
def apply_approved_recommendation(
    shop_id: int,
    product_id: int,
    scenario_id: int,
    body: ScenarioApplyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_product_access(shop_id, product_id, current_user, db)
    try:
        res = ScenarioOptimizer.apply_scenario(
            db=db,
            product_id=product_id,
            scenario_id=scenario_id,
            confirm=body.confirm,
        )
        return ScenarioApplyResponse(**res)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except AlreadyAppliedError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
