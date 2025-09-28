from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import List
from datetime import timedelta

# Import all necessary components from their new locations
from app.schemas import schemas
from app.database import SessionLocal, engine
from app.core import security
from app.crud import crud_user, crud_claim, crud_dss, crud_assets
from app.schemas import token as token_schema
# CORRECTED IMPORT: Import the specific module that contains your models
from app.models import db_models

# CORRECTED USAGE: Use the imported module to create tables
db_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="FRA DSS API with Authentication")

# Dependency to get a DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- NEW: Authentication and Security Dependencies ---
# CORRECTED: Define reusable_oauth2 here in main.py
reusable_oauth2 = OAuth2PasswordBearer(tokenUrl="/login/access-token")

def get_current_user(
    db: Session = Depends(get_db), token: str = Depends(reusable_oauth2) # Use the new local object
) -> db_models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = security.jwt.decode(
            token, security.settings.SECRET_KEY, algorithms=[security.settings.ALGORITHM]
        )
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = token_schema.TokenData(email=email)
    except security.JWTError:
        raise credentials_exception
    
    user = crud_user.get_user_by_email(db, email=token_data.email)
    if user is None:
        raise credentials_exception
    return user

def get_current_superuser(
    current_user: db_models.User = Depends(get_current_user),
) -> db_models.User:
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=403, detail="The user doesn't have enough privileges"
        )
    return current_user


# --- NEW: Authentication Endpoints ---
@app.post("/login/access-token", response_model=token_schema.Token)
def login_for_access_token(
    db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()
):
    user = crud_user.get_user_by_email(db, email=form_data.username)
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=security.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(
        subject=user.email, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/register", response_model=schemas.User)
def register_new_user(
    *,
    db: Session = Depends(get_db),
    user_in: schemas.UserCreate,
):
    user = crud_user.get_user_by_email(db, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system.",
        )
    
    claimant = crud_claim.get_claimant(db, claimant_id=user_in.claimant_id)
    if not claimant:
        raise HTTPException(
            status_code=404,
            detail=f"Claimant with ID {user_in.claimant_id} not found.",
        )

    new_user = crud_user.create_user(db=db, user=user_in)
    return new_user


# --- NEW: User Management Endpoints ---
@app.get("/api/users/me", response_model=schemas.User)
def read_current_user(
    current_user: db_models.User = Depends(get_current_user),
):
    return current_user

@app.post("/api/users/officials", response_model=schemas.User)
def create_new_official(
    *,
    db: Session = Depends(get_db),
    official_in: schemas.OfficialCreate,
    current_user: db_models.User = Depends(get_current_superuser),
):
    if not official_in.email.endswith("@gov.in"):
         raise HTTPException(
            status_code=400,
            detail="Official user emails must end with '@gov.in'",
        )
    user = crud_user.get_user_by_email(db, email=official_in.email)
    if user:
        raise HTTPException(
            status_code=400,
            detail="The user with this email already exists in the system.",
        )
    official = crud_user.create_official_user(db, user=official_in)
    return official


# --- Existing Endpoints (now implicitly protected if needed) ---
# To protect an endpoint, add: current_user: db_models.User = Depends(get_current_user)

# --- Claimant Endpoints ---
@app.post("/api/claimants/", response_model=schemas.Claimant)
def create_claimant(
    claimant: schemas.ClaimantCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    return crud_claim.create_claimant(db=db, claimant=claimant)

@app.get("/api/claimants/", response_model=List[schemas.Claimant])
def read_claimants(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    claimants = crud_claim.get_claimants(db, skip=skip, limit=limit)
    return claimants

# --- Claim Endpoints ---
@app.post("/api/claims/", response_model=schemas.Claim)
def create_claim(
    claim: schemas.ClaimCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    return crud_claim.create_claim(db=db, claim=claim)

@app.get("/api/claims/", response_model=List[schemas.Claim])
def read_claims(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    claims = crud_claim.get_claims(db, skip=skip, limit=limit)
    return claims

@app.get("/api/claims/{claim_id}", response_model=schemas.Claim)
def read_claim(
    claim_id: int, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    db_claim = crud_claim.get_claim(db, claim_id=claim_id)
    if db_claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return db_claim

# --- GeoAsset Endpoints ---
@app.get("/api/assets/", response_model=List[schemas.GeoAsset])
def read_assets(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    assets = crud_asset.get_geo_assets(db, skip=skip, limit=limit)
    return assets

# --- Government Scheme Endpoints ---
@app.post("/api/schemes/", response_model=schemas.GovtScheme)
def create_scheme(
    scheme: schemas.GovtSchemeCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_superuser) # PROTECTED (Superuser only)
):
    return crud_scheme.create_scheme(db=db, scheme=scheme)

@app.get("/api/schemes/", response_model=List[schemas.GovtScheme])
def read_schemes(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    schemes = crud_scheme.get_schemes(db, skip=skip, limit=limit)
    return schemes

# --- DSS Recommendation Endpoints ---
@app.get("/api/claims/{claim_id}/recommendations", response_model=List[schemas.DSSRecommendation])
def read_recommendations_for_claim(
    claim_id: int, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    recommendations = crud_scheme.get_recommendations_for_claim(db, claim_id=claim_id)
    return recommendations

@app.post("/api/recommendations/", response_model=schemas.DSSRecommendation)
def create_recommendation(
    recommendation: schemas.DSSRecommendationCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_superuser) # PROTECTED (Superuser only)
):
    return crud_scheme.create_recommendation(db=db, recommendation=recommendation)

