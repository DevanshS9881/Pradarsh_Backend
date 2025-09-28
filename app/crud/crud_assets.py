from sqlalchemy.orm import Session
from app.models import db_models

def get_geo_assets(db: Session, skip: int = 0, limit: int = 100):
    return db.query(db_models.GeoAsset).offset(skip).limit(limit).all()
