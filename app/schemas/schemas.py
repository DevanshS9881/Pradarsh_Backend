from pydantic import BaseModel, EmailStr, field_validator
from typing import List, Optional, Union, Dict, Any
from datetime import date
from geoalchemy2.elements import WKBElement
from geoalchemy2.shape import to_shape
from shapely.geometry import mapping

# --- (All existing schemas for User, Claimant, etc. remain unchanged) ---
class GeoJSONPolygon(BaseModel):
    type: str = "Polygon"
    coordinates: List[List[List[float]]]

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

class IFRFormDetails(BaseModel):
    spouse_name: Optional[str] = None
    parent_name: str
    address: str
    village: str
    gram_panchayat: str
    tehsil: str
    district: str
    is_scheduled_tribe: bool
    is_other_traditional_forest_dweller: bool
    family_members: Optional[List[Dict[str, Any]]] = None

class CFRFormDetails(BaseModel):
    village: str
    is_fdst_community: bool
    is_otfd_community: bool
    gram_panchayat: str
    tehsil: str
    district: str

class ClaimBase(BaseModel):
    claim_type: str
    status: str
    claimed_area_acres: float
    filing_date: date
    state: str

class ClaimCreate(ClaimBase):
    claimant_id: int
    plot_geometry: GeoJSONPolygon
    document_url: Optional[str] = None
    form_details: Union[IFRFormDetails, CFRFormDetails]

class Claim(ClaimBase):
    claim_id: int
    claimant: Claimant
    plot_geometry: GeoJSONPolygon
    form_details: Dict[str, Any] 
    document_url: Optional[str] = None

    @field_validator('plot_geometry', mode='before')
    @classmethod
    def convert_wkb_to_geojson(cls, v):
        if isinstance(v, WKBElement):
            return mapping(to_shape(v))
        return v

    class Config:
        from_attributes = True

# --- NEW: Schemas for the Deeply Nested FRA Areas API Response ---

class Coordinate(BaseModel):
    """Represents a single lat/lng coordinate pair."""
    lat: float
    lng: float

class ClaimDetail(BaseModel):
    """Represents the data for a single claim in the final list."""
    claim_type: str
    status: str
    claimed_area_acres: float
    filing_date: date
    claim_id: int
    claimant: Claimant
    coordinates: List[Coordinate]

class VillageData(BaseModel):
    """Represents a village and all the claims within it."""
    village_name: str
    claims: List[ClaimDetail]

class DistrictData(BaseModel):
    """Represents a district and all the villages within it."""
    district_name: str
    villages: List[VillageData]

# Note: The VillageClaim and DistrictData models are no longer needed for this structure.

# --- (Rest of your schemas for GeoAsset, Analysis, etc. remain unchanged) ---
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

