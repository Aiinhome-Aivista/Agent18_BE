"""performance_reports table."""
from sqlalchemy import Column, Integer, String, Date, DateTime, Text
from datetime import datetime
from app.database import Base


class PerformanceReport(Base):
    __tablename__ = "performance_reports"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    plant = Column(String(100), index=True, nullable=True)
    period_type = Column(String(20), index=True, nullable=True)
    period_start = Column(Date, nullable=True)
    period_end = Column(Date, nullable=True)

    executive_summary = Column(Text, nullable=True)
    full_narrative = Column(Text, nullable=True)

    kpi_scorecard_json = Column(Text, nullable=True)
    anomalies_json = Column(Text, nullable=True)
    drivers_json = Column(Text, nullable=True)
    recommendations_json = Column(Text, nullable=True)

    docx_path = Column(String(512), nullable=True)
    pdf_path = Column(String(512), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
