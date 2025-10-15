import os
import json
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from datetime import timedelta, date
from pydantic import BaseModel

# --- IMPORTS FOR YOUR FEATURES ---
from geoalchemy2.shape import to_shape
from app.database import SessionLocal, engine
from app.models import db_models
from app.schemas import schemas, token as token_schema
from app.core import security, config
from app.crud import crud_user, crud_claim, crud_dss, crud_assets
import google.generativeai as genai
from app.core.weather import get_average_rainfall

# This creates all your database tables
db_models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="FRA DSS API with Gemini Recommendation")

# --- DEPENDENCIES and AUTHENTICATION (Unchanged) ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

reusable_oauth2 = OAuth2PasswordBearer(tokenUrl="/login/access-token")

def get_current_user(db: Session = Depends(get_db), token: str = Depends(reusable_oauth2)) -> db_models.User:
    credentials_exception = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = security.jwt.decode(token, config.settings.SECRET_KEY, algorithms=[config.settings.ALGORITHM])
        email: str = payload.get("sub")
        if email is None: raise credentials_exception
        token_data = token_schema.TokenData(email=email)
    except security.JWTError:
        raise credentials_exception
    user = crud_user.get_user_by_email(db, email=token_data.email)
    if user is None: raise credentials_exception
    return user

def get_current_superuser(current_user: db_models.User = Depends(get_current_user)) -> db_models.User:
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="The user doesn't have enough privileges")
    return current_user

# --- YOUR ORIGINAL ENDPOINTS (Unchanged) ---
@app.post("/login/access-token", response_model=token_schema.Token)
def login_for_access_token(db: Session = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()):
    user = crud_user.get_user_by_email(db, email=form_data.username)
    if not user or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password", headers={"WWW-Authenticate": "Bearer"})
    access_token_expires = timedelta(minutes=config.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = security.create_access_token(subject=user.email, expires_delta=access_token_expires)
    return {"access_token": access_token, "token_type": "bearer"}

# ... (All your other endpoints like /register, /api/claims, /api/schemes, etc. remain here)

# --- GEMINI DSS HELPER FUNCTIONS (Unchanged) ---
genai.configure(api_key=config.settings.GEMINI_API_KEY)
ai_model = genai.GenerativeModel('gemini-pro-latest')

def get_scheme_priority(claimant: db_models.Claimant, scheme: db_models.GovtScheme) -> dict:
    prompt = f"""
    Analyze the case of a claimant from a forest-dwelling community for a government scheme.
    Claimant Info: - Name: {claimant.claimant_name}, - Type: {claimant.claimant_type}
    Scheme Info: - Name: {scheme.scheme_name}, - Description: {scheme.description}
    Task: Determine implementation priority. Provide a priority score from 1 (Low) to 5 (Critical) and a brief justification.
    Respond ONLY with a valid JSON object in the format: {{"priority": <score_number>, "justification": "<your_brief_justification>"}}
    """
    try:
        response = ai_model.generate_content(prompt)
        cleaned_text = response.text.strip().lstrip("```json").rstrip("```")
        return json.loads(cleaned_text)
    except Exception as e:
        print(f"Error processing Gemini API response: {e}")
        return {"priority": 0, "justification": "Error during AI analysis."}

def is_claimant_eligible(claim: db_models.Claim, scheme: db_models.GovtScheme, weather_data: dict) -> bool:
    rules = scheme.eligibility_rules
    if not rules: return True
    if 'claim_status' in rules and claim.status != rules['claim_status']: return False
    if 'claimant_type' in rules and claim.claimant.claimant_type != rules['claimant_type']: return False
    if 'max_average_daily_rainfall_mm' in rules and weather_data.get("average_daily_rainfall_mm", 999) > rules['max_average_daily_rainfall_mm']: return False
    if 'min_average_daily_rainfall_mm' in rules and weather_data.get("average_daily_rainfall_mm", 0) < rules['min_average_daily_rainfall_mm']: return False
    return True

# --- ✅ START: NEW ENDPOINT THAT RETURNS ONLY THE PRIORITY ORDER ✅ ---

@app.post("/api/claims/{claim_id}/get-priority-order", tags=["DSS Recommendations"])
async def get_priority_order_for_claim(
    claim_id: int,
    db: Session = Depends(get_db),
    current_user: db_models.User = Depends(get_current_user)
):
    """
    Analyzes a specific claim and returns only the ordered list of eligible 
    scheme names, sorted by AI-generated priority (highest first).
    """
    claim = crud_claim.get_claim(db, claim_id=claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    if not claim.location:
        raise HTTPException(status_code=400, detail="This claim has no location data.")

    location_point = to_shape(claim.location)
    weather_data = await get_average_rainfall(location_point.y, location_point.x)

    if "error" in weather_data:
        raise HTTPException(status_code=503, detail="Weather service is unavailable.")

    all_schemes = crud_dss.get_schemes(db)
    scheme_priorities = []

    # 1. Collect all eligible schemes and their AI priorities
    for scheme in all_schemes:
        if is_claimant_eligible(claim, scheme, weather_data):
            ai_analysis = get_scheme_priority(claim.claimant, scheme)
            scheme_priorities.append({
                "scheme_name": scheme.scheme_name,
                "priority": ai_analysis.get('priority', 0) # Default to 0 if priority is missing
            })

    # 2. Sort the list of schemes by priority, from highest to lowest
    sorted_schemes = sorted(scheme_priorities, key=lambda x: x['priority'], reverse=True)

    # 3. Extract only the names from the sorted list
    ordered_scheme_names = [s["scheme_name"] for s in sorted_schemes]

    # 4. Return the simple, ordered list
    return {
        "claimant_name": claim.claimant.claimant_name,
        "claim_id": claim.claim_id,
        "ordered_schemes": ordered_scheme_names
    }