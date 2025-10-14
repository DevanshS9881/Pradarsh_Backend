from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.params import Form
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List , Optional,Dict
from datetime import timedelta
from fastapi import File, UploadFile
from app.ocr_parser import perform_ocr, parse_form_text, FormDetails
from datetime import date
from geoalchemy2.shape import to_shape
from app import gee_analysis # Import the new GEE module
import io
import os
from PIL import Image
import pytesseract

# Import all necessary components from their new locations
from app.schemas import schemas
from app.database import SessionLocal, engine
from app.core import security
from app.crud import crud_user, crud_claim, crud_dss, crud_assets
from app.schemas import token as token_schema
# CORRECTED IMPORT: Import the specific module that contains your models
from app.models import db_models

from app.supabase_client import supabase

from typing import Any

# CORRECTED USAGE: Use the imported module to create tables
db_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="FRA DSS API with Authentication")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)
print(os.environ["PATH"])
pytesseract.pytesseract.tesseract_cmd = r"/usr/bin/tesseract"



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
# --- Claim Endpoints (UPDATED create_claim endpoint) ---

@app.post("/api/claims/", response_model=schemas.Claim)
def create_claim(
    db: Session = Depends(get_db),
    document: UploadFile = File(...),
    claim_data: str = Form(...),
    current_user: db_models.User = Depends(get_current_user)
):
    """
    Creates a new claim, uploading the PDF document to Supabase Storage.
    The claim data (including form_details) should be a JSON string.
    """
    # 1. Parse the JSON string from the form data into our Pydantic model
    try:
        claim_create_model = schemas.ClaimCreate.model_validate_json(claim_data)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid claim data format: {e}")

    # 2. Upload the file to Supabase Storage
    try:
        bucket_id = security.settings.SUPABASE_BUCKET_ID
        # Create a unique path for the file in the bucket
        file_path_in_bucket = f"documents/{claim_create_model.claimant_id}_{document.filename}"
        
        # Read file content into memory
        file_content = document.file.read()
        
        # Upload the file
        supabase.storage.from_(bucket_id).upload(
            path=file_path_in_bucket,
            file=file_content,
            file_options={"content-type": document.content_type, "upsert": "true"} # upsert allows overwriting
        )
        
        # Get the public URL for the uploaded file
        public_url = supabase.storage.from_(bucket_id).get_public_url(file_path_in_bucket)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file to Supabase: {e}")

    # 3. Assign the Supabase URL to the model before creating the DB record
    claim_create_model.document_url = public_url

    # 4. Create the claim in the database
    db_claim = crud_claim.create_claim(db=db, claim=claim_create_model)
    return db_claim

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
    assets = crud_assets.get_geo_assets(db, skip=skip, limit=limit)
    return assets

# --- Government Scheme Endpoints ---
@app.post("/api/schemes/", response_model=schemas.GovtScheme)
def create_scheme(
    scheme: schemas.GovtSchemeCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_superuser) # PROTECTED (Superuser only)
):
    return crud_dss.create_scheme(db=db, scheme=scheme)

@app.get("/api/schemes/", response_model=List[schemas.GovtScheme])
def read_schemes(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    schemes = crud_dss.get_schemes(db, skip=skip, limit=limit)
    return schemes

# --- DSS Recommendation Endpoints ---
@app.get("/api/claims/{claim_id}/recommendations", response_model=List[schemas.DSSRecommendation])
def read_recommendations_for_claim(
    claim_id: int, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # PROTECTED
):
    recommendations = crud_dss.get_recommendations_for_claim(db, claim_id=claim_id)
    return recommendations

@app.post("/api/recommendations/", response_model=schemas.DSSRecommendation)
def create_recommendation(
    recommendation: schemas.DSSRecommendationCreate, 
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_superuser) # PROTECTED (Superuser only)
):
    return crud_dss.create_recommendation(db=db, recommendation=recommendation)

# --- NEW: Geospatial Analysis Endpoints ---

@app.post("/api/analysis/claim/{claim_id}", response_model=schemas.AnalysisResponse)
def analyze_claim_land_cover(
    claim_id: int,
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_superuser) # Superuser protected
):
    """
    Triggers a Google Earth Engine analysis for the given claim's geometry.
    Saves the analysis report to the database and returns the result.
    """
    # 1. Fetch the claim and its geometry
    claim = crud_claim.get_claim(db=db, claim_id=claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")

    # The geometry from the DB is a WKBElement, convert it to a Shapely object
    claim_geometry = to_shape(claim.plot_geometry)

    # 2. Run the GEE analysis
    try:
        analysis_result = gee_analysis.perform_gee_analysis(claim_geometry)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"GEE Analysis Failed: {e}")

    # 3. Save the report to the database
    report_data = schemas.AnalysisReportCreate(
        claim_id=claim_id,
        analysis_date=date.today(),
        forest_percentage=analysis_result["stats"]["forest_percentage"],
        water_percentage=analysis_result["stats"]["water_percentage"],
        total_area_acres=analysis_result["stats"]["total_area_acres"],
        gee_map_id=analysis_result["map_data"]["mapid"],
        gee_map_token=analysis_result["map_data"]["token"]
    )
    crud_assets.create_analysis_report(db=db, report=report_data)

    # 4. Return the result to the user
    return analysis_result


@app.get("/api/analysis/claim/{claim_id}/reports", response_model=List[schemas.AnalysisReport])
def get_claim_analysis_reports(
    claim_id: int,
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user) # Protected
):
    """
    Retrieves all historical analysis reports for a specific claim.
    """
    reports = crud_assets.get_analysis_reports_for_claim(db=db, claim_id=claim_id)
    if not reports:
        raise HTTPException(status_code=404, detail="No analysis reports found for this claim.")
    return reports

# --- NEW: Endpoint for Grouped FRA Area Data ---
@app.get("/api/fra_areas/", response_model=Dict[str, Any])
def read_fra_areas_grouped(
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user)
):
    grouped_data = crud_claim.get_formatted_fra_areas(db)
    return grouped_data


@app.post("/api/ocr/parse-claim-form", response_model=FormDetails)
async def parse_claim_form_with_ocr(file: UploadFile = File(...)):
    file_content = await file.read()

    try:
        document = perform_ocr(file_content=file_content, mime_type=file.content_type)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing document: {e}")

    if not document.entities:
        raise HTTPException(status_code=400, detail="No form fields detected. Check the image quality or processor.")

    return parse_form_text(document)

@app.post("/ocr", summary="Perform OCR on an image", description="Upload an image file to extract text.")
async def perform_ocr(image: UploadFile = File(..., description="The image file to process.")):
    """
    Performs OCR on an uploaded image file.
    
    - *image*: The image file uploaded as multipart/form-data.
    """
    # Read the image content from the uploaded file
    file_contents = await image.read()

    # Verify that the uploaded file is an image
    if not image.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File provided is not an image.")

    try:
        # Use Pillow to open the image from the in-memory bytes
        img = Image.open(io.BytesIO(file_contents))

        # Perform OCR using pytesseract
        # The Tesseract call itself is synchronous (blocking)
        extracted_text = pytesseract.image_to_string(img)

        # Return the extracted text
        return {"filename": image.filename, "text": extracted_text}

    except Exception as e:
        # Raise an exception if anything goes wrong
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")