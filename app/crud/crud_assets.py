from sqlalchemy.orm import Session
from app.models import db_models
from app.schemas import schemas

def get_geo_assets(db: Session, skip: int = 0, limit: int = 100):
    return db.query(db_models.GeoAsset).offset(skip).limit(limit).all()


def create_analysis_report(db: Session, report: schemas.AnalysisReportCreate):
    """
    Creates a new analysis report in the database.
    """
    db_report = db_models.AnalysisReport(**report.model_dump())
    db.add(db_report)
    db.commit()
    db.refresh(db_report)
    return db_report

def get_analysis_reports_for_claim(db: Session, claim_id: int):
    """
    Retrieves all analysis reports for a given claim.
    """
    return db.query(db_models.AnalysisReport).filter(db_models.AnalysisReport.claim_id == claim_id).all()
