from app.database import SessionLocal, ensure_schema_updates
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.models.ml_model import TrainedModelRecord
from app.ml.demand_forecaster import DemandForecasterPipeline
from app.ml.price_response import PriceResponseEstimator


def train_all_eligible_products():
    """
    Trains and evaluates Module 3 (Demand Forecasting: Seasonal Naive, Random Forest, XGBoost)
    and Module 4 (Price-Response Estimation: Random Forest, XGBoost) for all eligible products
    in the database, persists Joblib artifacts to backend/saved_models/, and logs metrics to SQLite.
    """
    ensure_schema_updates()
    db = SessionLocal()
    try:
        products = db.query(Product).all()
        print(f"Found {len(products)} products in database. Starting Stage I model training...\n")

        for p in products:
            records = (
                db.query(SalesRecord)
                .filter(SalesRecord.product_id == p.product_id)
                .order_by(SalesRecord.sale_date.asc())
                .all()
            )
            print(f"=== Product [{p.product_id}] {p.product_name} ({p.data_sufficiency_status}, {len(records)} records) ===")

            if len(records) < 12:
                print(f"  -> Skipping ML training (insufficient observations: {len(records)} < 12).\n")
                continue

            # Module 3: Demand Forecasting
            fc_res = DemandForecasterPipeline.train_and_evaluate(
                shop_id=p.shop_id,
                product_id=p.product_id,
                sales_records=records,
            )
            db.query(TrainedModelRecord).filter(
                TrainedModelRecord.product_id == p.product_id,
                TrainedModelRecord.task_type == "demand_forecasting"
            ).delete()
            for comp in fc_res["comparisons"]:
                db.add(TrainedModelRecord(
                    product_id=p.product_id,
                    task_type="demand_forecasting",
                    model_name=comp["model_name"],
                    is_selected=comp["is_selected"],
                    mae=comp["mae"],
                    rmse=comp["rmse"],
                    wape=comp["wape"],
                    train_rows=fc_res["train_rows"],
                    test_rows=fc_res["test_rows"],
                    artifact_path=fc_res["artifact_path"] if comp["is_selected"] else None,
                    notes=fc_res["split_summary"]
                ))
            db.commit()

            print(f"  [Module 3: Demand Forecasting] {fc_res['split_summary']}")
            for comp in fc_res["comparisons"]:
                mark = "★" if comp["is_selected"] else " "
                print(f"   {mark} {comp['model_name']:16s} | Test MAE={comp['mae']:6.3f} | RMSE={comp['rmse']:6.3f} | WAPE={comp['wape']:5.2f}%")

            # Verify Joblib reload & 7-day prediction
            fc_7d = DemandForecasterPipeline.predict_next_7_days(p.shop_id, p.product_id, records)
            print(f"   -> 7-Day Forecast Total ({fc_7d['selected_model']}): {fc_7d['total_7_day_demand']} units")

            # Module 4: Price-Response Estimation
            constraint = db.query(ProductConstraint).filter(ProductConstraint.product_id == p.product_id).first()
            mrp = constraint.mrp if constraint else (p.current_price * 1.15)
            pr_res = PriceResponseEstimator.train_and_validate(
                shop_id=p.shop_id,
                product_id=p.product_id,
                sales_records=records,
                mrp=mrp,
            )
            db.query(TrainedModelRecord).filter(
                TrainedModelRecord.product_id == p.product_id,
                TrainedModelRecord.task_type == "price_response"
            ).delete()
            for comp in pr_res["comparisons"]:
                db.add(TrainedModelRecord(
                    product_id=p.product_id,
                    task_type="price_response",
                    model_name=comp["model_name"],
                    is_selected=comp["is_selected"],
                    mae=comp["mae"],
                    rmse=comp["rmse"],
                    wape=comp["wape"],
                    train_rows=pr_res["train_rows"],
                    test_rows=pr_res["test_rows"],
                    distinct_prices=pr_res["distinct_prices"],
                    artifact_path=pr_res["artifact_path"] if comp["is_selected"] else None,
                    notes="Sufficient price variation" if pr_res["sufficient_price_variation"] else "Insufficient price variation"
                ))
            db.commit()

            print(f"  [Module 4: Price-Response] Distinct prices={pr_res['distinct_prices']}, Promo obs={pr_res['promo_observations']}")
            for comp in pr_res["comparisons"]:
                mark = "★" if comp["is_selected"] else " "
                print(f"   {mark} {comp['model_name']:16s} | Test MAE={comp['mae']:6.3f} | RMSE={comp['rmse']:6.3f} | WAPE={comp['wape']:5.2f}%")
            print()

        print("All eligible models trained and persisted to backend/saved_models/!")
    finally:
        db.close()


if __name__ == "__main__":
    train_all_eligible_products()
