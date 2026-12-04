"""manufacturing_kpis table."""
from sqlalchemy import Column, Integer, String, Date, Float, DateTime, ForeignKey
from datetime import datetime
from app.database import Base


class ManufacturingKPI(Base):
    __tablename__ = "manufacturing_kpis"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id"), nullable=True, index=True)
    plant = Column(String(100), index=True, nullable=True)
    department = Column(String(100), nullable=True)
    line = Column(String(100), index=True, nullable=True)
    shift = Column(String(50), index=True, nullable=True)
    metric_date = Column(Date, index=True, nullable=True)
    period_type = Column(String(20), index=True, nullable=True)  # daily / weekly / monthly

    production_volume = Column(Float, nullable=True)
    target_volume = Column(Float, nullable=True)
    scrap_quantity = Column(Float, nullable=True)
    scrap_percent = Column(Float, nullable=True)
    oee = Column(Float, nullable=True)
    downtime_minutes = Column(Float, nullable=True)
    downtime_reason = Column(String(255), nullable=True)
    mtbf = Column(Float, nullable=True)
    mttr = Column(Float, nullable=True)
    copq = Column(Float, nullable=True)
    expense_actual = Column(Float, nullable=True)
    expense_budget = Column(Float, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
