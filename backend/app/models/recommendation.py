from datetime import datetime
from sqlalchemy import Column, Integer, Float, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import relationship
from app.database import Base

class RecommendationScenario(Base):
    __tablename__ = "recommendation_scenarios"

    scenario_id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.product_id", ondelete="CASCADE"), nullable=False)
    current_price = Column(Float, nullable=True)
    candidate_price = Column(Float, nullable=False)
    raw_predicted_demand = Column(Float, nullable=True)
    predicted_demand = Column(Float, nullable=False)
    fulfilled_demand = Column(Float, nullable=True)
    inventory_capped = Column(Boolean, default=False)
    promotion_type = Column(String(50), default="No Promotion")
    discount_pct = Column(Float, default=0.0)
    estimated_revenue = Column(Float, nullable=False)
    estimated_profit = Column(Float, nullable=False)
    profit_margin_pct = Column(Float, nullable=False)
    is_feasible = Column(Boolean, default=True)
    rank = Column(Integer, nullable=False)
    approval_status = Column(String(20), default="PENDING", nullable=False)
    decision_note = Column(Text, nullable=True)
    decided_at = Column(DateTime, nullable=True)
    applied_at = Column(DateTime, nullable=True)
    generated_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="recommendations")
