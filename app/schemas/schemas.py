from pydantic import BaseModel, EmailStr, field_validator
from typing import List, Optional, Union, Dict, Any
from datetime import date
from geoalchemy2.elements import WKBElement
from geoalchemy2.shape import to_shape
from shapely.geometry import mapping

# --- Base Schemas ---
class GeoJSONPolygon(BaseModel):
    type: str = "Polygon"
    coordinates: List[List[List[float]]]

# --- User Schemas ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    mobile_number: Optional[str] = None

class UserCreate(UserBase):
    password: str
    claimant_id: int

class OfficialCreate(UserBase):
    password: str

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
    mobile_number: Optional[str] = None

class ClaimantCreate(ClaimantBase):
    pass

class Claimant(ClaimantBase):
    claimant_id: int
    
    class Config:
        from_attributes = True

# --- NEW: Specific Form Detail Schemas ---

class IFRFormDetails(BaseModel):
    """ Pydantic model for Individual Forest Rights form data. """
    spouse_name: Optional[str] = None
    parent_name: str
    address: str
    gram_panchayat: str
    tehsil: str
    district: str
    is_scheduled_tribe: bool
    is_other_traditional_forest_dweller: bool
    family_members: Optional[List[Dict[str, Any]]] = None

class CFRFormDetails(BaseModel):
    """ Pydantic model for Community Forest Rights form data. """
    is_fdst_community: bool # Forest Dwelling Scheduled Tribe
    is_otfd_community: bool # Other Traditional Forest Dweller
    gram_panchayat: str
    tehsil: str
    district: str

# --- Claim Schemas (UPDATED) ---

class ClaimBase(BaseModel):
    claim_type: str # Should be 'IFR' or 'CFR'
    status: str
    claimed_area_acres: float
    filing_date: date
    state: str

class ClaimCreate(ClaimBase):
    claimant_id: int
    plot_geometry: GeoJSONPolygon
    
    # NEW: The URL for the PDF, provided upon creation
    document_url: Optional[str] = None
    
    # NEW: Use a Union to validate against either IFR or CFR form details
    form_details: Union[IFRFormDetails, CFRFormDetails]

class Claim(ClaimBase):
    claim_id: int
    claimant: Claimant
    plot_geometry: GeoJSONPolygon
    
    # NEW: form_details will be included in the response
    form_details: Dict[str, Any] 
    
    # NEW: document_url will be in the response
    document_url: Optional[str] = None

    @field_validator('plot_geometry', mode='before')
    @classmethod
    def convert_wkb_to_geojson(cls, v):
        if isinstance(v, WKBElement):
            return mapping(to_shape(v))
        return v

    class Config:
        from_attributes = True

class Coordinate(BaseModel):
    """Represents a single lat/lng coordinate pair."""
    lat: float
    lng: float

class VillageClaim(BaseModel):
    """Represents the data for a single claim within a village."""
    village_name: str
    claim_type: str
    status: str
    claimed_area_acres: float
    filing_date: date
    claim_id: int
    claimant: Claimant  # Reuses the existing Claimant schema
    coordinates: List[Coordinate]

class DistrictData(BaseModel):
    """Represents all the claims within a single district."""
    district_name: str
    villages: List[VillageClaim]        
        
# --- GeoAsset Schemas ---
class GeoAssetBase(BaseModel):
    asset_type: str
    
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

# --- Government Scheme Schemas ---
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

# --- GEE Analysis Schemas ---
class AnalysisStats(BaseModel):
    forest_percentage: float
    water_percentage: float
    total_area_acres: float

class MapData(BaseModel):
    mapid: str
    token: str

class AnalysisResponse(BaseModel):
    stats: AnalysisStats
    map_data: MapData

class AnalysisReportBase(BaseModel):
    claim_id: int
    analysis_date: date
    forest_percentage: float
    water_percentage: float
    total_area_acres: float
    gee_map_id: str
    gee_map_token: str

class AnalysisReportCreate(AnalysisReportBase):
    pass

class AnalysisReport(AnalysisReportBase):
    id: int
    class Config:
        from_attributes = True

