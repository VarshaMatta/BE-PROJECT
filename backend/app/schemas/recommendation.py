from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel

class ScenarioOut(BaseModel):
    scenario_id: Optional[int] = None
    product_id: Optional[int] = None
    current_price: Optional[float] = None
    candidate_price: float
    promotion_type: str = "No Promotion"
    discount_pct: float = 0.0
    estimated_daily_demand: Optional[float] = None
    raw_predicted_demand: Optional[float] = None
    fulfilled_demand: Optional[float] = None
    predicted_demand: float
    inventory_capped: bool = False
    uncertainty_low_7d: Optional[float] = None
    uncertainty_high_7d: Optional[float] = None
    estimated_revenue: float
    estimated_profit: float
    profit_margin_pct: float
    profit_vs_current: Optional[float] = None
    is_feasible: bool
    constraint_notes: List[str] = []
    violated_rules: List[str] = []
    rank: int
    approval_status: str = "PENDING"
    decision_note: Optional[str] = None
    decided_at: Optional[datetime] = None
    applied_at: Optional[datetime] = None
    generated_at: Optional[datetime] = None


class ScenarioDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    decision_note: Optional[str] = None


class ScenarioApplyRequest(BaseModel):
    confirm: bool


class ScenarioApplyResponse(BaseModel):
    scenario: ScenarioOut
    product_id: int
    previous_price: float
    new_current_price: float
    message: str


class FilterSummaryOut(BaseModel):
    total_evaluated: int = 0
    feasible_count: int = 0
    rejected_count: int = 0
    rejection_breakdown: Dict[str, int] = {}


class PaginatedHistoryResponse(BaseModel):
    items: List[ScenarioOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class RecommendationResponse(BaseModel):
    product_id: int
    product_name: str
    data_sufficiency_status: Optional[str] = None
    current_price: float
    cost_price: float
    mrp: float
    available_stock: Optional[int] = None
    horizon_days: int = 7
    min_allowed_price: float
    max_allowed_price: float
    baseline_scenario: Optional[ScenarioOut] = None
    recommended_scenario: Optional[ScenarioOut] = None
    scenarios: List[ScenarioOut] = []
    rejected_scenarios: List[ScenarioOut] = []
    filter_summary: FilterSummaryOut = FilterSummaryOut()
    model_used: str
    is_fallback: bool = False
    conflict_reasons: List[str] = []
    infeasible_scenarios_count: int = 0
    warnings: List[str] = []
    generated_at: datetime
