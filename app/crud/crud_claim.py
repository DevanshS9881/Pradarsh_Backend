from sqlalchemy.orm import Session, joinedload
from shapely.geometry import shape
from geoalchemy2.shape import to_shape
from app.models import db_models
from app.schemas import schemas

from collections import defaultdict
from typing import List

# --- Claimant CRUD ---
def get_claimant(db: Session, claimant_id: int):
    """
    Retrieves a single claimant from the database by their ID.
    """
    return db.query(db_models.Claimant).filter(db_models.Claimant.claimant_id == claimant_id).first()

def get_claimants(db: Session, skip: int = 0, limit: int = 100):
    """
    Retrieves a list of claimants with pagination.
    """
    return db.query(db_models.Claimant).offset(skip).limit(limit).all()

def create_claimant(db: Session, claimant: schemas.ClaimantCreate):
    """
    Creates a new claimant in the database.
    """
    db_claimant = db_models.Claimant(**claimant.model_dump())
    db.add(db_claimant)
    db.commit()
    db.refresh(db_claimant)
    return db_claimant

# --- Claim CRUD ---
def get_claim(db: Session, claim_id: int):
    """
    Retrieves a single claim from the database by its ID.
    """
    return db.query(db_models.Claim).filter(db_models.Claim.claim_id == claim_id).first()

def get_claims(db: Session, skip: int = 0, limit: int = 100):
    """
    Retrieves a list of claims with pagination.
    """
    return db.query(db_models.Claim).offset(skip).limit(limit).all()

def create_claim(db: Session, claim: schemas.ClaimCreate):
    """
    Creates a new claim in the database, now handling flexible form data and document URL.
    """
    # Convert GeoJSON from Pydantic model to a Shapely shape, then to WKT for PostGIS
    plot_shape = shape(claim.plot_geometry.model_dump())
    wkt_geometry = f'SRID=4326;{plot_shape.wkt}'
    
    # Create the SQLAlchemy model instance
    db_claim = db_models.Claim(
        claimant_id=claim.claimant_id,
        claim_type=claim.claim_type,
        status=claim.status,
        claimed_area_acres=claim.claimed_area_acres,
        filing_date=claim.filing_date,
        plot_geometry=wkt_geometry,
        # NEW: Convert the form_details Pydantic model to a dict for JSON storage
        form_details=claim.form_details.model_dump(), 
        # NEW: Save the document URL directly from the input schema
        document_url=claim.document_url,
        state=claim.state
        
    )
    
    # Add to session, commit, and refresh
    db.add(db_claim)
    db.commit()
    db.refresh(db_claim)
    return db_claim

# --- NEW: Function to get data grouped for the frontend ---


def get_formatted_fra_areas(db: Session):
    """
    Fetches all claims and transforms them into an array-based nested structure:
    {
        "West Bengal": [
            {
                "Paschim Bardhaman": [
                    {
                        "Raniganj": [ { claim1 }, { claim2 }, ... ]
                    },
                    {
                        "Andal": [ { claim1 }, { claim2 }, ... ]
                    }
                ]
            },
            {
                "Bankura": [ ... ]
            }
        ],
        "Odisha": [
            ...
        ]
    }
    """
    all_claims = db.query(db_models.Claim).options(joinedload(db_models.Claim.claimant)).all()
    
    # Temporary nested dict for grouping
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

    # Group data: state → district → village → [claims]
    for claim in all_claims:
        state = claim.state
        district = claim.form_details.get("district", "Unknown District")
        village = claim.form_details.get("village", "Unknown Village")

        claim_shape = to_shape(claim.plot_geometry)
        coordinates = [{"lat": y, "lng": x} for x, y in claim_shape.exterior.coords]

        claim_detail_data = schemas.ClaimDetail(
            claim_type=claim.claim_type,
            status=claim.status,
            claimed_area_acres=claim.claimed_area_acres,
            filing_date=claim.filing_date,
            claim_id=claim.claim_id,
            claimant=claim.claimant,
            coordinates=coordinates
        )

        grouped[state][district][village].append(claim_detail_data.model_dump())

    # Convert nested dicts to array-based structure
    fra_areas = {}
    for state, districts in grouped.items():
        state_list = []
        for district, villages in districts.items():
            district_list = []
            for village, claims in villages.items():
                district_list.append({village: claims})
            state_list.append({district: district_list})
        fra_areas[state] = state_list

    return fra_areas
