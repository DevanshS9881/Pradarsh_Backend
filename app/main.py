from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session
from typing import List

from . import crud, models, schemas
from .database import SessionLocal, engine

# This line creates the tables in your database based on your models.
models.Base.metadata.create_all(bind=engine)

app = FastAPI()

# Dependency to get a DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Claimant Endpoints ---
@app.post("/api/claimants/", response_model=schemas.Claimant)
def create_claimant(claimant: schemas.ClaimantCreate, db: Session = Depends(get_db)):
    return crud.create_claimant(db=db, claimant=claimant)

@app.get("/api/claimants/", response_model=List[schemas.Claimant])
def read_claimants(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """
    Retrieve a list of all claimants with pagination.
    """
    claimants = crud.get_claimants(db, skip=skip, limit=limit)
    return claimants

# --- Claim Endpoints ---
@app.post("/api/claims/", response_model=schemas.Claim)
def create_claim(claim: schemas.ClaimCreate, db: Session = Depends(get_db)):
    return crud.create_claim(db=db, claim=claim)

@app.get("/api/claims/", response_model=List[schemas.Claim])
def read_claims(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    claims = crud.get_claims(db, skip=skip, limit=limit)
    return claims

@app.get("/api/claims/{claim_id}", response_model=schemas.Claim)
def read_claim(claim_id: int, db: Session = Depends(get_db)):
    db_claim = crud.get_claim(db, claim_id=claim_id)
    if db_claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return db_claim

# --- GeoAsset Endpoints ---
@app.get("/api/assets/", response_model=List[schemas.GeoAsset])
def read_assets(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    assets = crud.get_geo_assets(db, skip=skip, limit=limit)
    return assets

# --- Government Scheme Endpoints ---
@app.post("/api/schemes/", response_model=schemas.GovtScheme)
def create_scheme(scheme: schemas.GovtSchemeCreate, db: Session = Depends(get_db)):
    return crud.create_scheme(db=db, scheme=scheme)

@app.get("/api/schemes/", response_model=List[schemas.GovtScheme])
def read_schemes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    schemes = crud.get_schemes(db, skip=skip, limit=limit)
    return schemes

# --- DSS Recommendation Endpoints ---
@app.get("/api/claims/{claim_id}/recommendations", response_model=List[schemas.DSSRecommendation])
def read_recommendations_for_claim(claim_id: int, db: Session = Depends(get_db)):
    # Here you would typically have your DSS logic.
    # For now, we are just reading existing recommendations.
    recommendations = crud.get_recommendations_for_claim(db, claim_id=claim_id)
    return recommendations

@app.post("/api/recommendations/", response_model=schemas.DSSRecommendation)
def create_recommendation(recommendation: schemas.DSSRecommendationCreate, db: Session = Depends(get_db)):
    return crud.create_recommendation(db=db, recommendation=recommendation)

