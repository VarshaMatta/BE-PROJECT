import time
from datetime import date, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database import Base
from app.models.constraint import ProductConstraint
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.shop import Shop
from app.models.user import User
from app.routers.products import (
    get_product_detail,
    get_product_sales_records_paginated,
    list_products_paginated,
)
from app.routers.recommendations import (
    decide_recommendation,
    generate_recommendations,
    get_recommendation_history_paginated,
)
from app.schemas.recommendation import ScenarioDecisionRequest


def _make_memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session(), engine


def _seed_many_products(db, count: int, email: str):
    user = User(name="Scale Tester", email=email, password_hash="x")
    db.add(user)
    db.flush()
    shop = Shop(user_id=user.user_id, shop_name=f"Scale Shop {count}")
    db.add(shop)
    db.flush()

    categories = ["Dairy", "Bakery", "Beverages", "Snacks", "Grains", "Personal Care"]
    statuses = ["ML READY", "LIMITED DATA", "COLD START"]
    base_date = date(2026, 9, 1)

    products = []
    for i in range(1, count + 1):
        cat = categories[i % len(categories)]
        st = statuses[i % len(statuses)]
        price = round(25.0 + (i % 90) * 1.5, 2)
        p = Product(
            shop_id=shop.shop_id,
            external_code=f"SKU{i:04d}",
            product_name=f"Grocery Item {i:04d} {cat}",
            category=cat,
            data_sufficiency_status=st,
            current_price=price,
        )
        products.append(p)

    db.add_all(products)
    db.flush()

    constraints = []
    sales = []
    for idx, p in enumerate(products, start=1):
        constraints.append(
            ProductConstraint(
                product_id=p.product_id,
                cost_price=round(p.current_price * 0.72, 2),
                mrp=round(p.current_price * 1.15, 2),
                max_discount_pct=15.0,
                min_margin_pct=10.0,
                max_price_change_pct=20.0,
                available_stock=10 + (idx * 7) % 300,
            )
        )
        # Seed 2 sales rows per product (plus 45 rows for product #1 to test sales pagination)
        rows_for_prod = 45 if idx == 1 else 2
        for d in range(rows_for_prod):
            qty = 0 if p.data_sufficiency_status == "COLD START" else (5 + ((idx + d) % 20))
            sales.append(
                SalesRecord(
                    product_id=p.product_id,
                    sale_date=base_date + timedelta(days=d),
                    selling_price=p.current_price,
                    quantity_sold=qty,
                    promotion="Percentage Discount" if d % 3 == 0 else "None",
                    discount_pct=10.0 if d % 3 == 0 else 0.0,
                    inventory=100 - d,
                )
            )

    db.bulk_save_objects(constraints)
    db.bulk_save_objects(sales)
    db.commit()
    return user, shop, products


@pytest.mark.parametrize("product_count", [20, 100, 500, 1050])
def test_paginated_products_across_scales_no_duplicates_or_omissions(product_count):
    db, engine = _make_memory_db()
    try:
        user, shop, _ = _seed_many_products(db, product_count, email=f"scale_{product_count}@example.com")

        page_size = 100 if product_count >= 500 else 25
        seen_ids = []
        t0 = time.perf_counter()
        first_page = list_products_paginated(
            shop_id=shop.shop_id,
            page=1,
            page_size=page_size,
            status_filter=None,
            category=None,
            search=None,
            sort_by="product_name",
            sort_dir="asc",
            current_user=user,
            db=db,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert elapsed_ms < 2000.0
        assert first_page.total == product_count
        assert len(first_page.items) == min(page_size, product_count)
        assert sum(
            [
                first_page.status_counts["ML READY"],
                first_page.status_counts["LIMITED DATA"],
                first_page.status_counts["COLD START"],
            ]
        ) == product_count

        # Walk all pages and verify zero duplicates and zero omissions
        seen_ids.extend(item.product_id for item in first_page.items)
        for p_num in range(2, first_page.total_pages + 1):
            pg = list_products_paginated(
                shop_id=shop.shop_id,
                page=p_num,
                page_size=page_size,
                status_filter=None,
                category=None,
                search=None,
                sort_by="product_name",
                sort_dir="asc",
                current_user=user,
                db=db,
            )
            seen_ids.extend(item.product_id for item in pg.items)

        assert len(seen_ids) == product_count
        assert len(set(seen_ids)) == product_count

        # Verify global search finds items from later pages (case-insensitive partial match by name & SKU)
        target_sku = f"SKU{product_count:04d}".lower()
        search_res = list_products_paginated(
            shop_id=shop.shop_id,
            page=1,
            page_size=25,
            status_filter=None,
            category=None,
            search=target_sku,
            sort_by="product_name",
            sort_dir="asc",
            current_user=user,
            db=db,
        )
        assert search_res.total == 1
        assert search_res.items[0].external_code == f"SKU{product_count:04d}"

        # Verify sorting by price, stock, and unit profit across all items
        price_desc = list_products_paginated(
            shop_id=shop.shop_id,
            page=1,
            page_size=25,
            status_filter="ML READY",
            category="Dairy",
            search=None,
            sort_by="current_price",
            sort_dir="desc",
            current_user=user,
            db=db,
        )
        prices = [item.current_price for item in price_desc.items]
        assert prices == sorted(prices, reverse=True)
        assert all(item.category == "Dairy" and item.data_sufficiency_status == "ML READY" for item in price_desc.items)

        stock_asc = list_products_paginated(
            shop_id=shop.shop_id,
            page=1,
            page_size=25,
            status_filter=None,
            category=None,
            search=None,
            sort_by="available_stock",
            sort_dir="asc",
            current_user=user,
            db=db,
        )
        stocks = [item.available_stock for item in stock_asc.items]
        assert stocks == sorted(stocks)
    finally:
        db.close()
        engine.dispose()


def test_sales_records_and_recommendation_history_pagination():
    db, engine = _make_memory_db()
    try:
        user, shop, products = _seed_many_products(db, 25, email="sales_hist@example.com")
        first_prod = products[0]

        # Sales pagination (45 records seeded for product #1)
        s_p1 = get_product_sales_records_paginated(
            shop_id=shop.shop_id,
            product_id=first_prod.product_id,
            page=1,
            page_size=10,
            search=None,
            sort_by="sale_date",
            sort_dir="desc",
            current_user=user,
            db=db,
        )
        assert s_p1.total == 45
        assert s_p1.total_pages == 5
        assert len(s_p1.items) == 10
        assert [r.sale_date for r in s_p1.items] == sorted([r.sale_date for r in s_p1.items], reverse=True)

        # Search filtering on promotion type
        promo_only = get_product_sales_records_paginated(
            shop_id=shop.shop_id,
            product_id=first_prod.product_id,
            page=1,
            page_size=50,
            search="discount",
            sort_by="total_amount",
            sort_dir="desc",
            current_user=user,
            db=db,
        )
        assert promo_only.total == 15
        assert all("Discount" in r.promotion for r in promo_only.items)

        # Selecting product detail never mixes another product's data
        detail = get_product_detail(shop_id=shop.shop_id, product_id=products[10].product_id, current_user=user, db=db)
        assert detail.external_code == products[10].external_code
        assert detail.record_count == 2

        # Recommendation history pagination
        gen = generate_recommendations(
            shop_id=shop.shop_id,
            product_id=first_prod.product_id,
            model_type="auto",
            horizon_days=7,
            current_user=user,
            db=db,
        )
        for idx, sc in enumerate(gen.scenarios):
            decide_recommendation(
                shop_id=shop.shop_id,
                product_id=first_prod.product_id,
                scenario_id=sc.scenario_id,
                body=ScenarioDecisionRequest(decision="APPROVED" if idx % 2 == 0 else "REJECTED"),
                current_user=user,
                db=db,
            )

        hist_page = get_recommendation_history_paginated(
            shop_id=shop.shop_id,
            product_id=first_prod.product_id,
            page=1,
            page_size=2,
            status_filter="REVIEWED",
            sort_by="estimated_profit",
            sort_dir="desc",
            current_user=user,
            db=db,
        )
        assert hist_page.total == len(gen.scenarios)
        assert len(hist_page.items) <= 2
        profits = [h.estimated_profit for h in hist_page.items]
        assert profits == sorted(profits, reverse=True)
    finally:
        db.close()
        engine.dispose()
