import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from app.models.upload import CSVUpload
from app.models.product import Product
from app.models.sales import SalesRecord
from app.models.constraint import ProductConstraint
from app.services.product_analysis_service import ProductAnalysisService

class CSVService:
    REQUIRED_FIELDS = ["product_id", "date", "quantity_sold", "selling_price"]
    OPTIONAL_FIELDS = ["product_name", "category", "promotion", "discount_pct", "inventory", "cost_price", "mrp"]

    @staticmethod
    def preview_csv(file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Reads raw CSV, extracts headers, auto-suggests column mappings, and returns first 5 preview rows.
        """
        if not filename.lower().endswith(".csv"):
            raise ValueError("Unsupported file type. Please upload a .csv file.")

        if len(file_bytes) > 50 * 1024 * 1024:
            raise ValueError("File size exceeds maximum limit of 50 MB.")

        try:
            df = pd.read_csv(pd.io.common.BytesIO(file_bytes), nrows=10)
        except Exception as e:
            raise ValueError(f"Failed to parse CSV file: {str(e)}")

        if df.empty:
            raise ValueError("The uploaded CSV file is empty.")

        columns = list(df.columns)
        suggested_mapping = {}
        for col in columns:
            col_clean = str(col).strip().lower().replace("_", "").replace(" ", "")
            if col_clean in ["productid", "itemcode", "sku", "productcode", "itemid", "code"]:
                suggested_mapping[col] = "product_id"
            elif col_clean in ["productname", "itemname", "name", "title", "description"]:
                suggested_mapping[col] = "product_name"
            elif col_clean in ["date", "saledate", "txndate", "transactiondate", "time"]:
                suggested_mapping[col] = "date"
            elif col_clean in ["quantity", "quantitysold", "units", "qty", "unitssold", "volume"]:
                suggested_mapping[col] = "quantity_sold"
            elif col_clean in ["price", "sellingprice", "rate", "unitprice", "amount"]:
                suggested_mapping[col] = "selling_price"
            elif col_clean in ["category", "dept", "department", "group"]:
                suggested_mapping[col] = "category"
            elif col_clean in ["promo", "promotion", "promotiontype", "discountflag", "offer"]:
                suggested_mapping[col] = "promotion"
            elif col_clean in ["discount", "discountpct", "discountpercentage", "disc"]:
                suggested_mapping[col] = "discount_pct"
            elif col_clean in ["inventory", "stock", "availablestock", "qtyonhand"]:
                suggested_mapping[col] = "inventory"
            elif col_clean in ["cost", "costprice", "unitcost", "cogs"]:
                suggested_mapping[col] = "cost_price"
            elif col_clean in ["mrp", "maxretailprice", "listprice"]:
                suggested_mapping[col] = "mrp"

        df_clean = df.fillna("")
        preview_data = df_clean.head(5).to_dict(orient="records")

        return {
            "filename": filename,
            "total_columns": len(columns),
            "columns": columns,
            "suggested_mapping": suggested_mapping,
            "preview": preview_data
        }

    @staticmethod
    def validate_and_clean(file_bytes: bytes, mapping: Dict[str, str]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Applies mapping, validates data types and ranges, identifies duplicates,
        cleans dataset, and returns cleaned DataFrame and detailed summary metrics.
        """
        mapped_targets = list(mapping.values())
        for req in CSVService.REQUIRED_FIELDS:
            if req not in mapped_targets:
                raise ValueError(f"Required field '{req}' is not mapped to any column.")

        df = pd.read_csv(pd.io.common.BytesIO(file_bytes))
        total_rows = len(df)

        if total_rows == 0:
            raise ValueError("CSV contains 0 rows of data.")

        target_to_source = {v: k for k, v in mapping.items() if v != "ignore"}
        rename_dict = {source: target for target, source in target_to_source.items()}
        df = df.rename(columns=rename_dict)

        allowed_cols = CSVService.REQUIRED_FIELDS + CSVService.OPTIONAL_FIELDS
        df = df[[c for c in allowed_cols if c in df.columns]]

        # Normalize optional text fields
        if "category" not in df.columns:
            df["category"] = "General"
        else:
            df["category"] = df["category"].fillna("General").astype(str).str.strip()

        if "promotion" not in df.columns:
            df["promotion"] = "None"
        else:
            df["promotion"] = df["promotion"].fillna("None").astype(str).str.strip()

        if "product_name" in df.columns:
            df["product_name"] = df["product_name"].fillna("").astype(str).str.strip()
        else:
            df["product_name"] = ""

        # Optional numeric fields
        if "discount_pct" in df.columns:
            df["discount_pct"] = pd.to_numeric(df["discount_pct"], errors="coerce").fillna(0.0).clip(lower=0.0, upper=100.0)
        else:
            df["discount_pct"] = 0.0

        if "inventory" in df.columns:
            df["inventory"] = pd.to_numeric(df["inventory"], errors="coerce")
        else:
            df["inventory"] = np.nan

        if "cost_price" in df.columns:
            df["cost_price"] = pd.to_numeric(df["cost_price"], errors="coerce")
        else:
            df["cost_price"] = np.nan

        if "mrp" in df.columns:
            df["mrp"] = pd.to_numeric(df["mrp"], errors="coerce")
        else:
            df["mrp"] = np.nan

        issues = []

        # Validate selling_price
        missing_price_count = df["selling_price"].isna().sum()
        df["selling_price"] = pd.to_numeric(df["selling_price"], errors="coerce")
        invalid_price_count = (df["selling_price"] <= 0).sum() + df["selling_price"].isna().sum() - missing_price_count

        if missing_price_count > 0:
            issues.append({"issue_type": "Missing Selling Price", "description": "rows contain missing selling price", "count": int(missing_price_count)})
        if invalid_price_count > 0:
            issues.append({"issue_type": "Invalid Selling Price", "description": "rows contain selling price <= 0", "count": int(invalid_price_count)})

        # Validate quantity_sold
        missing_qty_count = df["quantity_sold"].isna().sum()
        df["quantity_sold"] = pd.to_numeric(df["quantity_sold"], errors="coerce")
        invalid_qty_count = (df["quantity_sold"] < 0).sum() + df["quantity_sold"].isna().sum() - missing_qty_count

        if missing_qty_count > 0 or invalid_qty_count > 0:
            issues.append({"issue_type": "Invalid Quantity", "description": "rows contain invalid or negative quantities", "count": int(missing_qty_count + invalid_qty_count)})

        # Parse date
        df["parsed_date"] = pd.to_datetime(df["date"], errors="coerce")
        invalid_date_count = df["parsed_date"].isna().sum()
        if invalid_date_count > 0:
            issues.append({"issue_type": "Invalid Date", "description": "rows contain unparseable dates", "count": int(invalid_date_count)})

        # Validate product_id
        df["product_id_str"] = df["product_id"].astype(str).str.strip()
        invalid_product_count = (df["product_id_str"].isin(["", "nan", "None", "null"])).sum()
        if invalid_product_count > 0:
            issues.append({"issue_type": "Invalid Product ID", "description": "rows contain missing product identifiers", "count": int(invalid_product_count)})

        invalid_mask = (
            df["selling_price"].isna() | (df["selling_price"] <= 0) |
            df["quantity_sold"].isna() | (df["quantity_sold"] < 0) |
            df["parsed_date"].isna() |
            df["product_id_str"].isin(["", "nan", "None", "null"])
        )

        invalid_rows_count = int(invalid_mask.sum())
        valid_df = df[~invalid_mask].copy()

        # Duplicate detection
        dup_mask = valid_df.duplicated(subset=["product_id_str", "parsed_date", "selling_price", "quantity_sold"])
        duplicate_rows_count = int(dup_mask.sum())
        if duplicate_rows_count > 0:
            issues.append({"issue_type": "Duplicate Rows", "description": "duplicate transaction rows detected", "count": duplicate_rows_count})

        cleaned_df = valid_df[~dup_mask].copy()
        valid_rows_count = len(cleaned_df)
        products_found = int(cleaned_df["product_id_str"].nunique()) if not cleaned_df.empty else 0

        date_range_start = None
        date_range_end = None
        if not cleaned_df.empty:
            min_date = cleaned_df["parsed_date"].min()
            max_date = cleaned_df["parsed_date"].max()
            date_range_start = min_date.strftime("%d %b %Y")
            date_range_end = max_date.strftime("%d %b %Y")

        summary = {
            "total_rows": total_rows,
            "valid_rows": valid_rows_count,
            "duplicate_rows": duplicate_rows_count,
            "invalid_rows": invalid_rows_count,
            "products_found": products_found,
            "date_range_start": date_range_start,
            "date_range_end": date_range_end,
            "issues": issues,
            "is_valid": valid_rows_count > 0
        }

        return cleaned_df, summary

    @staticmethod
    def process_and_save(db: Session, shop_id: int, filename: str, cleaned_df: pd.DataFrame, summary: Dict[str, Any]) -> CSVUpload:
        upload = CSVUpload(
            shop_id=shop_id,
            filename=filename,
            total_rows=summary["total_rows"],
            valid_rows=summary["valid_rows"],
            duplicate_rows=summary["duplicate_rows"],
            invalid_rows=summary["invalid_rows"],
        )
        db.add(upload)
        db.flush()

        product_cache: Dict[str, Product] = {}
        existing_products = db.query(Product).filter(Product.shop_id == shop_id).all()
        for p in existing_products:
            product_cache[p.external_code] = p

        sales_to_insert = []
        products_to_update = set()

        for _, row in cleaned_df.iterrows():
            ext_code = str(row["product_id_str"]).strip()
            cat = str(row["category"]).strip() or "General"
            p_name = str(row["product_name"]).strip()
            price = float(row["selling_price"])
            disc_pct = float(row["discount_pct"]) if pd.notna(row["discount_pct"]) else 0.0
            inv_val = int(row["inventory"]) if pd.notna(row["inventory"]) and row["inventory"] >= 0 else None
            cost_val = float(row["cost_price"]) if pd.notna(row["cost_price"]) and row["cost_price"] > 0 else None
            mrp_val = float(row["mrp"]) if pd.notna(row["mrp"]) and row["mrp"] > 0 else None

            if ext_code not in product_cache:
                new_p = Product(
                    shop_id=shop_id,
                    external_code=ext_code,
                    product_name=p_name if p_name and p_name != "nan" else f"Product {ext_code}",
                    category=cat if cat != "nan" else "General",
                    current_price=price,
                    data_sufficiency_status="COLD START"
                )
                db.add(new_p)
                db.flush()
                product_cache[ext_code] = new_p

                default_constraint = ProductConstraint(
                    product_id=new_p.product_id,
                    cost_price=round(cost_val, 2) if cost_val else round(price * 0.75, 2),
                    mrp=round(mrp_val, 2) if mrp_val else round(price * 1.15, 2),
                    max_discount_pct=15.0,
                    min_margin_pct=10.0,
                    max_price_change_pct=20.0,
                    available_stock=inv_val if inv_val is not None else 100
                )
                db.add(default_constraint)
            else:
                # Update product name if CSV provided a non-empty name
                if p_name and p_name != "nan" and product_cache[ext_code].product_name.startswith("Product "):
                    product_cache[ext_code].product_name = p_name
                if inv_val is not None or cost_val is not None or mrp_val is not None:
                    existing_c = db.query(ProductConstraint).filter(ProductConstraint.product_id == product_cache[ext_code].product_id).first()
                    if existing_c:
                        if inv_val is not None:
                            existing_c.available_stock = inv_val
                        if cost_val is not None:
                            existing_c.cost_price = round(cost_val, 2)
                        if mrp_val is not None:
                            existing_c.mrp = round(mrp_val, 2)

            product = product_cache[ext_code]
            products_to_update.add(product.product_id)

            sales_record = SalesRecord(
                product_id=product.product_id,
                upload_id=upload.upload_id,
                sale_date=row["parsed_date"].date(),
                selling_price=price,
                quantity_sold=int(row["quantity_sold"]),
                promotion=str(row["promotion"]),
                discount_pct=disc_pct,
                inventory=inv_val
            )
            sales_to_insert.append(sales_record)

        db.bulk_save_objects(sales_to_insert)
        db.commit()

        for pid in products_to_update:
            ProductAnalysisService.update_product_stats(db, pid)

        return upload
