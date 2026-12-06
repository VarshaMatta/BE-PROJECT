import math
from typing import List, Optional
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import asc, desc, func, or_
from app.database import get_db
from app.models.user import User
from app.models.shop import Shop
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.schemas.product import (
    PaginatedProductsResponse,
    PaginatedSalesRecordsResponse,
    ProductDetailResponse,
    ProductOut,
    SalesRecordOut,
)
from app.services.product_analysis_service import ProductAnalysisService
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/shops/{shop_id}/products", tags=["Products & Analytics"])

def check_shop_access(shop_id: int, current_user: User, db: Session) -> Shop:
    shop = db.query(Shop).filter(Shop.shop_id == shop_id, Shop.user_id == current_user.user_id).first()
    if not shop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shop not found or access denied.")
    return shop

def _build_product_agg_query(
    db: Session,
    shop_id: int,
    status_filter: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
):
    sales_agg = (
        db.query(
            SalesRecord.product_id.label("agg_pid"),
            func.count(SalesRecord.record_id).label("record_count"),
            func.count(func.distinct(SalesRecord.selling_price)).label("price_point_count"),
            func.coalesce(func.sum(SalesRecord.quantity_sold), 0).label("total_units_sold"),
            func.coalesce(func.sum(SalesRecord.quantity_sold * SalesRecord.selling_price), 0.0).label("total_revenue"),
        )
        .group_by(SalesRecord.product_id)
        .subquery()
    )

    rec_cnt = func.coalesce(sales_agg.c.record_count, 0)
    price_pts = func.coalesce(sales_agg.c.price_point_count, 0)
    units_sold = func.coalesce(sales_agg.c.total_units_sold, 0)
    revenue = func.coalesce(sales_agg.c.total_revenue, 0.0)
    stock_col = func.coalesce(ProductConstraint.available_stock, 0)
    unit_profit_col = func.coalesce(
        Product.current_price - ProductConstraint.cost_price,
        0.0,
    )

    query = (
        db.query(
            Product,
            rec_cnt.label("record_count"),
            price_pts.label("price_point_count"),
            units_sold.label("total_units_sold"),
            revenue.label("total_revenue"),
            stock_col.label("available_stock"),
            ProductConstraint.cost_price.label("cost_price"),
            unit_profit_col.label("estimated_unit_profit"),
        )
        .outerjoin(sales_agg, Product.product_id == sales_agg.c.agg_pid)
        .outerjoin(ProductConstraint, Product.product_id == ProductConstraint.product_id)
        .filter(Product.shop_id == shop_id)
    )

    if status_filter and status_filter.upper() != "ALL":
        query = query.filter(Product.data_sufficiency_status == status_filter.upper())

    if category and category.upper() != "ALL":
        query = query.filter(Product.category == category)

    if search and search.strip():
        s_pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.product_name.ilike(s_pattern),
                Product.external_code.ilike(s_pattern),
                Product.category.ilike(s_pattern),
            )
        )

    sort_map = {
        "product_name": Product.product_name,
        "external_code": Product.external_code,
        "category": Product.category,
        "current_price": Product.current_price,
        "available_stock": stock_col,
        "estimated_unit_profit": unit_profit_col,
        "record_count": rec_cnt,
        "price_point_count": price_pts,
        "total_units_sold": units_sold,
        "total_revenue": revenue,
        "data_sufficiency_status": Product.data_sufficiency_status,
        "created_at": Product.product_id,
    }
    return query, sort_map


def _row_to_product_out(row) -> ProductOut:
    p = row[0]
    return ProductOut(
        product_id=p.product_id,
        shop_id=p.shop_id,
        external_code=p.external_code,
        product_name=p.product_name,
        category=p.category,
        data_sufficiency_status=p.data_sufficiency_status,
        current_price=p.current_price,
        available_stock=int(row.available_stock or 0),
        cost_price=round(float(row.cost_price), 2) if row.cost_price is not None else None,
        estimated_unit_profit=round(float(row.estimated_unit_profit or 0.0), 2),
        record_count=int(row.record_count or 0),
        price_point_count=int(row.price_point_count or 0),
        total_units_sold=int(row.total_units_sold or 0),
        total_revenue=round(float(row.total_revenue or 0.0), 2),
        created_at=p.created_at,
    )


@router.get("", response_model=List[ProductOut])
def list_products(
    shop_id: int,
    status_filter: Optional[str] = Query(None, description="All, ML READY, LIMITED DATA, COLD START"),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: Optional[int] = Query(None, ge=1, le=5000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_access(shop_id, current_user, db)
    query, _ = _build_product_agg_query(db, shop_id, status_filter, category, search)
    query = query.order_by(Product.product_id.desc())
    if limit is not None:
        query = query.limit(limit)
    rows = query.all()
    return [_row_to_product_out(r) for r in rows]


@router.get("/paginated", response_model=PaginatedProductsResponse)
def list_products_paginated(
    shop_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    status_filter: Optional[str] = Query(None, description="All, ML READY, LIMITED DATA, COLD START"),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("created_at"),
    sort_dir: str = Query("desc"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_access(shop_id, current_user, db)

    # Status counts across shop (respecting search & category filters so badges stay accurate)
    base_count_q = db.query(
        Product.data_sufficiency_status,
        func.count(Product.product_id),
    ).filter(Product.shop_id == shop_id)
    if category and category.upper() != "ALL":
        base_count_q = base_count_q.filter(Product.category == category)
    if search and search.strip():
        s_pattern = f"%{search.strip()}%"
        base_count_q = base_count_q.filter(
            or_(
                Product.product_name.ilike(s_pattern),
                Product.external_code.ilike(s_pattern),
                Product.category.ilike(s_pattern),
            )
        )
    grouped_counts = dict(base_count_q.group_by(Product.data_sufficiency_status).all())
    status_counts = {
        "All": int(sum(grouped_counts.values())),
        "ML READY": int(grouped_counts.get("ML READY", 0)),
        "LIMITED DATA": int(grouped_counts.get("LIMITED DATA", 0)),
        "COLD START": int(grouped_counts.get("COLD START", 0)),
    }

    categories_rows = (
        db.query(Product.category)
        .filter(Product.shop_id == shop_id)
        .distinct()
        .order_by(Product.category.asc())
        .all()
    )
    categories = [r[0] for r in categories_rows if r[0]]

    query, sort_map = _build_product_agg_query(db, shop_id, status_filter, category, search)
    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)

    sort_col = sort_map.get(sort_by, Product.product_id)
    order_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)
    rows = (
        query.order_by(order_expr, Product.product_id.desc())
        .offset((safe_page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return PaginatedProductsResponse(
        items=[_row_to_product_out(r) for r in rows],
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
        status_counts=status_counts,
        categories=categories,
    )

@router.get("/{product_id}", response_model=ProductDetailResponse)
def get_product_detail(
    shop_id: int,
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_access(shop_id, current_user, db)
    product = db.query(Product).filter(Product.product_id == product_id, Product.shop_id == shop_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")

    constraint = db.query(ProductConstraint).filter(ProductConstraint.product_id == product_id).first()
    mrp = constraint.mrp if constraint else None
    cost = constraint.cost_price if constraint else None
    stock = constraint.available_stock if constraint else None

    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
    rec_count = len(records)
    prices = [r.selling_price for r in records]
    qtys = [r.quantity_sold for r in records]
    price_pts = len(set(round(p, 2) for p in prices))
    non_zero = sum(1 for q in qtys if q > 0)
    total_units = int(sum(qtys))
    total_rev = round(sum(r.selling_price * r.quantity_sold for r in records), 2)
    avg_daily = round(total_units / max(1, rec_count), 2) if rec_count else 0.0
    promo_obs = sum(1 for r in records if (r.promotion and r.promotion.lower() != "none") or (r.discount_pct and r.discount_pct > 0))

    history_days = 0
    start_str = None
    end_str = None
    if records:
        start_date = records[0].sale_date
        end_date = records[-1].sale_date
        history_days = max(1, (end_date - start_date).days)
        start_str = start_date.strftime("%d %b %Y")
        end_str = end_date.strftime("%d %b %Y")

    note = ProductAnalysisService.sufficiency_explanation(
        product.data_sufficiency_status, rec_count, price_pts, history_days
    )

    return ProductDetailResponse(
        product_id=product.product_id,
        product_name=product.product_name,
        external_code=product.external_code,
        category=product.category,
        data_sufficiency_status=product.data_sufficiency_status,
        sufficiency_note=note,
        current_price=product.current_price,
        mrp=mrp,
        cost_price=cost,
        available_stock=stock,
        history_days=history_days,
        price_point_count=price_pts,
        record_count=rec_count,
        non_zero_sales_count=non_zero,
        avg_daily_sales=avg_daily,
        total_units_sold=total_units,
        total_revenue=total_rev,
        min_price_seen=round(min(prices), 2) if prices else None,
        max_price_seen=round(max(prices), 2) if prices else None,
        price_std=round(float(np.std(prices)), 2) if len(prices) > 1 else 0.0,
        promo_observations=promo_obs,
        date_range_start=start_str,
        date_range_end=end_str
    )

@router.get("/{product_id}/charts")
def get_product_charts(
    shop_id: int,
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_access(shop_id, current_user, db)
    records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()

    sales_history = []
    price_history = []
    for r in records:
        d_str = r.sale_date.strftime("%d %b %y")
        sales_history.append({
            "date": d_str,
            "quantity_sold": r.quantity_sold,
            "selling_price": r.selling_price,
            "promotion": r.promotion or "None"
        })
        price_history.append({
            "date": d_str,
            "selling_price": r.selling_price,
            "discount_pct": r.discount_pct or 0.0
        })

    return {
        "sales_history": sales_history,
        "price_history": price_history
    }


@router.get("/{product_id}/sales", response_model=PaginatedSalesRecordsResponse)
def get_product_sales_records_paginated(
    shop_id: int,
    product_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None),
    sort_by: str = Query("sale_date"),
    sort_dir: str = Query("desc"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_shop_access(shop_id, current_user, db)
    product = db.query(Product).filter(Product.product_id == product_id, Product.shop_id == shop_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")

    total_amount_expr = SalesRecord.quantity_sold * SalesRecord.selling_price
    query = db.query(SalesRecord).filter(SalesRecord.product_id == product_id)

    if search and search.strip():
        s_pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                func.strftime("%Y-%m-%d", SalesRecord.sale_date).ilike(s_pattern),
                SalesRecord.promotion.ilike(s_pattern),
            )
        )

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)

    sort_map = {
        "sale_date": SalesRecord.sale_date,
        "selling_price": SalesRecord.selling_price,
        "quantity_sold": SalesRecord.quantity_sold,
        "discount_pct": SalesRecord.discount_pct,
        "inventory": SalesRecord.inventory,
        "total_amount": total_amount_expr,
    }
    sort_col = sort_map.get(sort_by, SalesRecord.sale_date)
    order_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)

    rows = (
        query.order_by(order_expr, SalesRecord.record_id.desc())
        .offset((safe_page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = [
        SalesRecordOut(
            record_id=r.record_id,
            sale_date=r.sale_date,
            selling_price=round(float(r.selling_price), 2),
            quantity_sold=int(r.quantity_sold),
            promotion=r.promotion or "None",
            discount_pct=round(float(r.discount_pct or 0.0), 1),
            inventory=r.inventory,
            total_amount=round(float(r.selling_price * r.quantity_sold), 2),
        )
        for r in rows
    ]

    return PaginatedSalesRecordsResponse(
        items=items,
        total=total,
        page=safe_page,
        page_size=page_size,
        total_pages=total_pages,
    )
