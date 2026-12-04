from datetime import date
from typing import List, Dict, Any, Tuple
import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.product import Product
from app.models.sales import SalesRecord

class ProductAnalysisService:
    # Baseline experimental thresholds (can be tuned via empirical evaluation)
    MIN_RECORDS_ML_READY = 30
    MIN_HISTORY_DAYS_ML_READY = 60
    MIN_DISTINCT_PRICES_ML_READY = 3
    MIN_NON_ZERO_SALES_ML_READY = 15

    @staticmethod
    def evaluate_sufficiency(record_count: int, distinct_prices: int, history_days: int, non_zero_sales: int) -> str:
        """
        Rule-based data sufficiency classifier:
        - ML READY: Sufficient historical span, price variation, and non-zero observations.
        - LIMITED DATA: Historical records exist, but insufficient for reliable full-model training.
        - COLD START: Insufficient information for a product-specific forecast.
        Note: Thresholds are experimental baseline criteria rather than universal constants.
        """
        if record_count == 0 or non_zero_sales == 0:
            return "COLD START"

        if (
            record_count >= ProductAnalysisService.MIN_RECORDS_ML_READY
            and history_days >= ProductAnalysisService.MIN_HISTORY_DAYS_ML_READY
            and distinct_prices >= ProductAnalysisService.MIN_DISTINCT_PRICES_ML_READY
            and non_zero_sales >= ProductAnalysisService.MIN_NON_ZERO_SALES_ML_READY
        ):
            return "ML READY"

        return "LIMITED DATA"

    @staticmethod
    def sufficiency_explanation(status: str, record_count: int, distinct_prices: int, history_days: int) -> str:
        if status == "ML READY":
            return (
                f"Eligible for trained ML forecasting and price-response modeling "
                f"({record_count} observations across {history_days} days with {distinct_prices} distinct price levels)."
            )
        elif status == "LIMITED DATA":
            return (
                f"Partial history available ({record_count} observations, {distinct_prices} price points, {history_days} days). "
                f"Baseline forecasting or fallback heuristics recommended with uncertainty warnings."
            )
        return "Insufficient historical sales records for product-specific ML modeling (Cold Start)."

    @staticmethod
    def update_product_stats(db: Session, product_id: int):
        records = db.query(SalesRecord).filter(SalesRecord.product_id == product_id).order_by(SalesRecord.sale_date.asc()).all()
        product = db.query(Product).filter(Product.product_id == product_id).first()
        if not product:
            return

        if not records:
            product.data_sufficiency_status = "COLD START"
            db.commit()
            return

        record_count = len(records)
        distinct_prices = len(set(round(r.selling_price, 2) for r in records))
        start_date = records[0].sale_date
        end_date = records[-1].sale_date
        history_days = max(1, (end_date - start_date).days)
        non_zero_sales = len([r for r in records if r.quantity_sold > 0])

        status = ProductAnalysisService.evaluate_sufficiency(record_count, distinct_prices, history_days, non_zero_sales)
        latest_price = records[-1].selling_price

        product.data_sufficiency_status = status
        product.current_price = latest_price
        db.commit()

    @staticmethod
    def resolve_cold_start_prior(db: Session, shop_id: int, product: Product) -> Tuple[float, float, str]:
        """
        Computes a statistical daily demand and price prior for Cold Start / ultra-sparse
        products from same-category items first, then shop-wide items, then a safe default.
        """
        if product.category:
            cat_stats = (
                db.query(
                    func.avg(SalesRecord.quantity_sold),
                    func.avg(SalesRecord.selling_price),
                    func.count(SalesRecord.sale_id),
                )
                .join(Product, SalesRecord.product_id == Product.product_id)
                .filter(
                    Product.shop_id == shop_id,
                    Product.product_id != product.product_id,
                    Product.category == product.category,
                )
                .first()
            )
            if cat_stats and cat_stats[2] and cat_stats[2] > 0 and cat_stats[0] is not None:
                p_price = product.current_price if product.current_price and product.current_price > 0 else float(cat_stats[1] or 50.0)
                return round(max(0.5, float(cat_stats[0])), 2), round(p_price, 2), f"'{product.category}' category shop average"

        shop_stats = (
            db.query(
                func.avg(SalesRecord.quantity_sold),
                func.avg(SalesRecord.selling_price),
                func.count(SalesRecord.sale_id),
            )
            .join(Product, SalesRecord.product_id == Product.product_id)
            .filter(
                Product.shop_id == shop_id,
                Product.product_id != product.product_id,
            )
            .first()
        )
        if shop_stats and shop_stats[2] and shop_stats[2] > 0 and shop_stats[0] is not None:
            p_price = product.current_price if product.current_price and product.current_price > 0 else float(shop_stats[1] or 50.0)
            return round(max(0.5, float(shop_stats[0])), 2), round(p_price, 2), "shop-wide average daily sales"

        p_price = product.current_price if product.current_price and product.current_price > 0 else 50.0
        return 1.0, round(float(p_price), 2), "conservative cold-start baseline"
