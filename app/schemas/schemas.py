from pydantic import BaseModel, EmailStr, field_validator
from typing import List, Optional
from datetime import date
from geoalchemy2.elements import WKBElement
from geoalchemy2.shape import to_shape
from shapely.geometry import mapping

# Pydantic models for data validation and response shaping.

class GeoJSONPolygon(BaseModel):
    type: str = "Polygon"
    coordinates: List[List[List[float]]]

# --- NEW: User Schemas for Authentication ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    mobile_number: Optional[str] = None

class UserCreate(UserBase):
    password: str
    claimant_id: int # Required for a normal user to link to their record

class OfficialCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = None

class User(UserBase):
    id: int
    is_official: bool
    is_superuser: bool
    claimant_id: Optional[int] = None

    class Config:
        from_attributes = True

# --- Claimant Schemas ---
class ClaimantBase(BaseModel):
    claimant_name: str
    claimant_type: str
    village_id: int
    # --- NEW: Mobile number field added ---
    mobile_number: Optional[str] = None

class ClaimantCreate(ClaimantBase):
    pass

class Claimant(ClaimantBase):
    claimant_id: int
    
    class Config:
        from_attributes = True

# --- Claim Schemas ---
class ClaimBase(BaseModel):
    claim_type: str
    status: str
    claimed_area_acres: float
    filing_date: date

class ClaimCreate(ClaimBase):
    claimant_id: int
    plot_geometry: GeoJSONPolygon # Expect GeoJSON for creation

class Claim(ClaimBase):
    claim_id: int
    claimant: Claimant
    plot_geometry: GeoJSONPolygon

    @field_validator('plot_geometry', mode='before')
    @classmethod
    def convert_wkb_to_geojson(cls, v):
        if isinstance(v, WKBElement):
            return mapping(to_shape(v))
        return v

    class Config:
        from_attributes = True

# --- GeoAsset Schemas ---
class GeoAssetBase(BaseModel):
    asset_type: str
    detection_source: Optional[str] = None
    
class GeoAssetCreate(GeoAssetBase):
    asset_geometry: GeoJSONPolygon

class GeoAsset(GeoAssetBase):
    asset_id: int
    asset_geometry: GeoJSONPolygon

    @field_validator('asset_geometry', mode='before')
    @classmethod
    def convert_wkb_asset_to_geojson(cls, v):
        if isinstance(v, WKBElement):
            return mapping(to_shape(v))
        return v
        
    class Config:
        from_attributes = True

# --- Government Scheme Schemas (DSS) ---
class GovtSchemeBase(BaseModel):
    scheme_name: str
    description: Optional[str] = None
    eligibility_rules: Optional[dict] = None

class GovtSchemeCreate(GovtSchemeBase):
    pass

class GovtScheme(GovtSchemeBase):
    scheme_id: int

    class Config:
        from_attributes = True

# --- DSS Recommendation Schemas ---
class DSSRecommendationBase(BaseModel):
    reasoning: Optional[str] = None

class DSSRecommendationCreate(DSSRecommendationBase):
    claim_id: int
    scheme_id: int

class DSSRecommendation(DSSRecommendationBase):
    recommendation_id: int
    claim_id: int
    scheme: GovtScheme

    class Config:
        from_attributes = True
