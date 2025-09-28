from sqlalchemy.orm import Session, joinedload
from shapely.geometry import shape
from . import models, schemas

# --- Claimant CRUD ---
def get_claimant(db: Session, claimant_id: int):
    return db.query(models.Claimant).filter(models.Claimant.claimant_id == claimant_id).first()

def get_claimants(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Claimant).offset(skip).limit(limit).all()

def create_claimant(db: Session, claimant: schemas.ClaimantCreate):
    db_claimant = models.Claimant(**claimant.model_dump())
    db.add(db_claimant)
    db.commit()
    db.refresh(db_claimant)
    return db_claimant

# --- Claim CRUD ---
def get_claim(db: Session, claim_id: int):
    return db.query(models.Claim).filter(models.Claim.claim_id == claim_id).first()

def get_claims(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Claim).offset(skip).limit(limit).all()

def create_claim(db: Session, claim: schemas.ClaimCreate):
    # Convert GeoJSON dict to WKT for PostGIS
    plot_shape = shape(claim.plot_geometry.model_dump())
    wkt_geometry = f'SRID=4326;{plot_shape.wkt}'
    
    db_claim = models.Claim(
        claimant_id=claim.claimant_id,
        claim_type=claim.claim_type,
        status=claim.status,
        claimed_area_acres=claim.claimed_area_acres,
        filing_date=claim.filing_date,
        plot_geometry=wkt_geometry
    )
    db.add(db_claim)
    db.commit()
    db.refresh(db_claim)
    return db_claim

# --- GeoAsset CRUD ---
def get_geo_assets(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.GeoAsset).offset(skip).limit(limit).all()

# --- GovtScheme CRUD ---
def get_scheme(db: Session, scheme_id: int):
    return db.query(models.GovtScheme).filter(models.GovtScheme.scheme_id == scheme_id).first()

def get_schemes(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.GovtScheme).offset(skip).limit(limit).all()

def create_scheme(db: Session, scheme: schemas.GovtSchemeCreate):
    db_scheme = models.GovtScheme(**scheme.model_dump())
    db.add(db_scheme)
    db.commit()
    db.refresh(db_scheme)
    return db_scheme

# --- DSSRecommendation CRUD ---
def get_recommendations_for_claim(db: Session, claim_id: int):
    # Use joinedload to efficiently fetch the related scheme info
    return db.query(models.DSSRecommendation).options(
        joinedload(models.DSSRecommendation.scheme)
    ).filter(models.DSSRecommendation.claim_id == claim_id).all()

def create_recommendation(db: Session, recommendation: schemas.DSSRecommendationCreate):
    db_recommendation = models.DSSRecommendation(**recommendation.model_dump())
    db.add(db_recommendation)
    db.commit()
    db.refresh(db_recommendation)
    return db_recommendation

