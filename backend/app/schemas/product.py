from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel

class ProductOut(BaseModel):
    product_id: int
    shop_id: int
    external_code: str
    product_name: str
    category: str
    data_sufficiency_status: str
    current_price: float
    available_stock: Optional[int] = 0
    cost_price: Optional[float] = None
    estimated_unit_profit: Optional[float] = 0.0
    record_count: Optional[int] = 0
    price_point_count: Optional[int] = 0
    total_units_sold: Optional[int] = 0
    total_revenue: Optional[float] = 0.0
    created_at: datetime

    class Config:
        from_attributes = True


class PaginatedProductsResponse(BaseModel):
    items: List[ProductOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    status_counts: dict
    categories: List[str]


class SalesRecordOut(BaseModel):
    record_id: int
    sale_date: date
    selling_price: float
    quantity_sold: int
    promotion: str
    discount_pct: float
    inventory: Optional[int] = None
    total_amount: float


class PaginatedSalesRecordsResponse(BaseModel):
    items: List[SalesRecordOut]
    total: int
    page: int
    page_size: int
    total_pages: int

class ProductDetailResponse(BaseModel):
    product_id: int
    product_name: str
    external_code: str
    category: str
    data_sufficiency_status: str
    sufficiency_note: str
    current_price: float
    mrp: Optional[float] = None
    cost_price: Optional[float] = None
    available_stock: Optional[int] = None
    history_days: int
    price_point_count: int
    record_count: int
    non_zero_sales_count: int
    avg_daily_sales: float
    total_units_sold: int
    total_revenue: float
    min_price_seen: Optional[float] = None
    max_price_seen: Optional[float] = None
    price_std: float = 0.0
    promo_observations: int = 0
    date_range_start: Optional[str] = None
    date_range_end: Optional[str] = None

class SalesHistoryPoint(BaseModel):
    date: str
    quantity_sold: int
    selling_price: float

class PriceHistoryPoint(BaseModel):
    date: str
    selling_price: float
