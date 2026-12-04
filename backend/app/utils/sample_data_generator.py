import os
import csv
import math
import random
from datetime import datetime, timedelta
from app.database import SessionLocal, ensure_schema_updates
from app.models.user import User
from app.models.shop import Shop
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.models.upload import CSVUpload
from app.services.product_analysis_service import ProductAnalysisService
from app.auth.password import hash_password


def generate_synthetic_csv(output_path: str, days: int = 180) -> str:
    """
    Generates a clearly labelled SYNTHETIC retail pricing & promotion CSV dataset
    for controlled demonstrations, chronological model training, and functional testing.
    Includes all Dataset B fields:
    Date, Product_ID, Product_Name, Category, Selling_Price, Cost_Price,
    Units_Sold, Promotion_Type, Discount_Percentage, Inventory, MRP.
    """
    random.seed(42)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    today = datetime.utcnow().date()
    start_date = today - timedelta(days=days - 1)

    catalog = [
        {"id": "MLK101", "name": "Amul Milk 1L", "cat": "Dairy", "cost": 52.0, "mrp": 68.0, "prices": [58.0, 60.0, 62.0, 64.0, 68.0], "base_qty": 28, "stock": 140},
        {"id": "BRD202", "name": "Whole Wheat Bread", "cat": "Bakery", "cost": 25.0, "mrp": 40.0, "prices": [32.0, 34.0, 36.0, 38.0, 40.0], "base_qty": 34, "stock": 120},
        {"id": "BIS303", "name": "Butter Biscuits 200g", "cat": "Snacks", "cost": 14.0, "mrp": 25.0, "prices": [18.0, 20.0, 22.0, 25.0], "base_qty": 45, "stock": 200},
        {"id": "OAT606", "name": "Rolled Oats 1kg", "cat": "Staples", "cost": 115.0, "mrp": 160.0, "prices": [132.0, 140.0, 148.0, 160.0], "base_qty": 16, "stock": 85},
    ]

    rows = []
    for item in catalog:
        mrp = item["mrp"]
        base_qty = item["base_qty"]
        current_price = item["prices"][len(item["prices"]) // 2]

        for d_idx in range(days):
            curr_date = start_date + timedelta(days=d_idx)
            # Change price every ~14 days or on promo weekends to create realistic price regimes
            if d_idx % 14 == 0:
                current_price = random.choice(item["prices"])

            dow = curr_date.weekday()
            is_weekend = 1 if dow >= 5 else 0

            # Promotional weeks occasionally apply lower price & promo tag
            is_promo = (d_idx % 21 in [5, 6, 7]) or (current_price <= item["prices"][0])
            eff_price = item["prices"][0] if (d_idx % 21 in [5, 6, 7]) else current_price
            disc_pct = round(max(0.0, ((mrp - eff_price) / mrp) * 100.0), 1)
            promo_type = "Percentage Discount" if is_promo and disc_pct > 0 else "None"

            # Synthetic demand function with seasonality + price sensitivity + promo lift + noise
            price_factor = (mrp / eff_price) ** 1.35
            weekend_factor = 1.25 if is_weekend else 0.95
            promo_factor = 1.18 if promo_type != "None" else 1.0
            seasonal_wave = 1.0 + 0.12 * math.sin(2 * math.pi * d_idx / 30.0)
            noise = random.gauss(0, max(1.5, base_qty * 0.08))

            units = max(1, int(round(base_qty * price_factor * weekend_factor * promo_factor * seasonal_wave + noise)))
            inv = max(10, item["stock"] - (d_idx % 10) * 3)

            rows.append([
                curr_date.strftime("%Y-%m-%d"),
                item["id"],
                item["name"],
                item["cat"],
                f"{eff_price:.2f}",
                f"{item['cost']:.2f}",
                units,
                promo_type,
                f"{disc_pct:.1f}",
                inv,
                f"{mrp:.2f}",
            ])

    # Also add 1 Limited Data product (20 days) for data sufficiency demonstration
    for d_idx in range(20):
        curr_date = today - timedelta(days=19 - d_idx)
        eff_price = 45.0 if d_idx % 2 == 0 else 48.0
        rows.append([
            curr_date.strftime("%Y-%m-%d"),
            "JUC404",
            "Mango Juice 1L",
            "Beverages",
            f"{eff_price:.2f}",
            "32.00",
            random.randint(8, 18),
            "Percentage Discount" if eff_price < 48.0 else "None",
            f"{round((50.0 - eff_price)/50.0*100, 1)}",
            60,
            "50.00",
        ])

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Date", "Product_ID", "Product_Name", "Category", "Selling_Price",
            "Cost_Price", "Units_Sold", "Promotion_Type", "Discount_Percentage", "Inventory", "MRP"
        ])
        writer.writerows(rows)

    return output_path


def seed_database(reset_freshmart_sales: bool = False):
    ensure_schema_updates()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "alex@freshmart.com").first()
        if not user:
            user = User(
                name="Alex Kumar",
                email="alex@freshmart.com",
                password_hash=hash_password("Password123!")
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        shop = db.query(Shop).filter(Shop.user_id == user.user_id, Shop.shop_name == "FreshMart").first()
        if not shop:
            shop = Shop(
                user_id=user.user_id,
                shop_name="FreshMart",
                business_type="Supermarket"
            )
            db.add(shop)
            db.commit()
            db.refresh(shop)

        csv_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "synthetic_retail_pricing_promotion.csv")
        )
        generate_synthetic_csv(csv_path, days=180)

        existing_products = db.query(Product).filter(Product.shop_id == shop.shop_id).all()
        if reset_freshmart_sales and existing_products:
            for p in existing_products:
                db.delete(p)
            db.commit()
            existing_products = []

        if not existing_products:
            from app.services.csv_service import CSVService
            with open(csv_path, "rb") as f:
                raw_bytes = f.read()
            mapping = {
                "Date": "date",
                "Product_ID": "product_id",
                "Product_Name": "product_name",
                "Category": "category",
                "Selling_Price": "selling_price",
                "Cost_Price": "cost_price",
                "Units_Sold": "quantity_sold",
                "Promotion_Type": "promotion",
                "Discount_Percentage": "discount_pct",
                "Inventory": "inventory",
                "MRP": "mrp",
            }
            cleaned_df, summary = CSVService.validate_and_clean(raw_bytes, mapping)
            CSVService.process_and_save(
                db, shop.shop_id, "synthetic_retail_pricing_promotion.csv", cleaned_df, summary
            )

            # Add 1 Cold Start product (0 sales) for data sufficiency demonstration
            cold_prod = Product(
                shop_id=shop.shop_id,
                external_code="CHP505",
                product_name="Masala Chips 100g",
                category="Snacks",
                current_price=20.0,
                data_sufficiency_status="COLD START"
            )
            db.add(cold_prod)
            db.commit()
            db.refresh(cold_prod)
            db.add(ProductConstraint(
                product_id=cold_prod.product_id,
                cost_price=12.0,
                mrp=20.0,
                max_discount_pct=15.0,
                min_margin_pct=10.0,
                max_price_change_pct=20.0,
                available_stock=75
            ))
            db.commit()

        print("Database seeded with synthetic demonstration data successfully!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(reset_freshmart_sales=True)
