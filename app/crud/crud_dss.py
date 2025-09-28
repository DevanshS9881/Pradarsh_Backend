from sqlalchemy.orm import Session, joinedload
from app.models import db_models
from app.schemas import schemas

# --- GovtScheme CRUD ---
def get_scheme(db: Session, scheme_id: int):
    return db.query(db_models.GovtScheme).filter(db_models.GovtScheme.scheme_id == scheme_id).first()

def get_schemes(db: Session, skip: int = 0, limit: int = 100):
    return db.query(db_models.GovtScheme).offset(skip).limit(limit).all()

def create_scheme(db: Session, scheme: schemas.GovtSchemeCreate):
    db_scheme = db_models.GovtScheme(**scheme.model_dump())
    db.add(db_scheme)
    db.commit()
    db.refresh(db_scheme)
    return db_scheme

# --- DSSRecommendation CRUD ---
def get_recommendations_for_claim(db: Session, claim_id: int):
    # Use joinedload to efficiently fetch the related scheme info
    return db.query(db_models.DSSRecommendation).options(
        joinedload(db_models.DSSRecommendation.scheme)
    ).filter(db_models.DSSRecommendation.claim_id == claim_id).all()

def create_recommendation(db: Session, recommendation: schemas.DSSRecommendationCreate):
    db_recommendation = db_models.DSSRecommendation(**recommendation.model_dump())
    db.add(db_recommendation)
    db.commit()
    db.refresh(db_recommendation)
    return db_recommendation
