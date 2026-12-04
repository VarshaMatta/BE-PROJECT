from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def ensure_schema_updates():
    """
    Lightweight migration helper for SQLite so new columns added to models
    are safely appended to existing database tables without wiping data.
    """
    Base.metadata.create_all(bind=engine)
    if "sqlite" not in settings.DATABASE_URL:
        return

    alterations = [
        ("sales_records", "discount_pct", "FLOAT DEFAULT 0.0"),
        ("sales_records", "inventory", "INTEGER"),
        ("product_constraints", "max_price_change_pct", "FLOAT DEFAULT 20.0"),
        ("recommendation_scenarios", "current_price", "FLOAT"),
        ("recommendation_scenarios", "raw_predicted_demand", "FLOAT"),
        ("recommendation_scenarios", "fulfilled_demand", "FLOAT"),
        ("recommendation_scenarios", "inventory_capped", "BOOLEAN DEFAULT 0"),
        ("recommendation_scenarios", "promotion_type", "VARCHAR(50) DEFAULT 'No Promotion'"),
        ("recommendation_scenarios", "discount_pct", "FLOAT DEFAULT 0.0"),
        ("recommendation_scenarios", "approval_status", "VARCHAR(20) DEFAULT 'PENDING'"),
        ("recommendation_scenarios", "decision_note", "TEXT"),
        ("recommendation_scenarios", "decided_at", "DATETIME"),
        ("recommendation_scenarios", "applied_at", "DATETIME"),
    ]
    with engine.begin() as conn:
        for table_name, col_name, col_def in alterations:
            res = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
            existing_cols = {row[1] for row in res}
            if existing_cols and col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
