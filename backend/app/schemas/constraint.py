from typing import Optional, List
from pydantic import BaseModel, Field

class ConstraintInput(BaseModel):
    cost_price: float = Field(..., gt=0, description="Cost price of product")
    mrp: float = Field(..., gt=0, description="Maximum retail price")
    max_discount_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    min_margin_pct: float = Field(default=0.0, ge=0.0, lt=100.0)
    max_price_change_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0, description="Maximum permitted price change (%) from current price")
    current_price: Optional[float] = Field(default=None, gt=0, description="Current selling price used for max price change check")
    available_stock: int = Field(default=0, ge=0)

class ConstraintCheckItem(BaseModel):
    label: str
    passed: bool
    detail: str

class ConstraintEvaluationResponse(BaseModel):
    is_valid: bool
    min_allowed_price: Optional[float] = None
    max_allowed_price: Optional[float] = None
    base_min_price: Optional[float] = None
    base_max_price: Optional[float] = None
    status_title: str
    status_description: str
    checks: List[ConstraintCheckItem] = []
    conflict_reasons: List[str] = []
