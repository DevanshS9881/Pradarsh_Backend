from sqlalchemy.orm import Session
from shapely.geometry import shape
from app.models import db_models
from app.schemas import schemas

# --- Claimant CRUD ---
def get_claimant(db: Session, claimant_id: int):
    return db.query(db_models.Claimant).filter(db_models.Claimant.claimant_id == claimant_id).first()

def get_claimants(db: Session, skip: int = 0, limit: int = 100):
    return db.query(db_models.Claimant).offset(skip).limit(limit).all()

def create_claimant(db: Session, claimant: schemas.ClaimantCreate):
    db_claimant = db_models.Claimant(**claimant.model_dump())
    db.add(db_claimant)
    db.commit()
    db.refresh(db_claimant)
    return db_claimant

# --- Claim CRUD ---
def get_claim(db: Session, claim_id: int):
    return db.query(db_models.Claim).filter(db_models.Claim.claim_id == claim_id).first()

def get_claims(db: Session, skip: int = 0, limit: int = 100):
    return db.query(db_models.Claim).offset(skip).limit(limit).all()

def create_claim(db: Session, claim: schemas.ClaimCreate):
    # Convert GeoJSON dict to WKT for PostGIS
    plot_shape = shape(claim.plot_geometry.model_dump())
    wkt_geometry = f'SRID=4326;{plot_shape.wkt}'
    
    db_claim = db_models.Claim(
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
