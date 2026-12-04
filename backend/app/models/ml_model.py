from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class TrainedModelRecord(Base):
    __tablename__ = "trained_models"

    model_id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.product_id", ondelete="CASCADE"), nullable=False)
    task_type = Column(String(50), nullable=False)       # "demand_forecasting" or "price_response"
    model_name = Column(String(100), nullable=False)     # "Seasonal Naive", "Random Forest", "XGBoost"
    is_selected = Column(Boolean, default=False)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    wape = Column(Float, nullable=True)
    train_rows = Column(Integer, default=0)
    test_rows = Column(Integer, default=0)
    distinct_prices = Column(Integer, default=0)
    artifact_path = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    trained_at = Column(DateTime, default=datetime.utcnow)

    product = relationship("Product", back_populates="trained_models")
