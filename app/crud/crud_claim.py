from sqlalchemy.orm import Session, joinedload
from shapely.geometry import shape
from geoalchemy2.shape import to_shape
from app.models import db_models
from app.schemas import schemas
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
    Fetches all claims and transforms them into a nested dictionary
    grouped by state and district, formatted for the frontend visualization.
    """
    # Eagerly load the claimant data along with the claims
    all_claims = db.query(db_models.Claim).options(joinedload(db_models.Claim.claimant)).all()
    
    fra_areas = {}

    for claim in all_claims:
        state = claim.state
        # Safely get district and village from the JSON form_details
        district = claim.form_details.get("district", "Unknown District")
        village = claim.form_details.get("village", claim.claimant.claimant_name) # Fallback to claimant name

        # Convert geometry from WKBElement to a Shapely object, then to lat/lng format
        claim_shape = to_shape(claim.plot_geometry)
        coordinates = [{"lat": y, "lng": x} for x, y in claim_shape.exterior.coords]

        # Use the Pydantic model to structure the village-level data
        village_claim_data = schemas.VillageClaim(
            village_name=village,
            claim_type=claim.claim_type,
            status=claim.status,
            claimed_area_acres=claim.claimed_area_acres,
            filing_date=claim.filing_date,
            claim_id=claim.claim_id,
            claimant=claim.claimant, # Pass the ORM object directly
            coordinates=coordinates
        )

        # Build the nested dictionary structure
        if state not in fra_areas:
            fra_areas[state] = []

        # Find if a dictionary for this district already exists
        district_entry = next((d for d in fra_areas[state] if d["district_name"] == district), None)

        if district_entry:
            # If the district exists, append the new village claim
            district_entry["villages"].append(village_claim_data.model_dump())
        else:
            # If the district doesn't exist, create a new entry for it
            fra_areas[state].append({
                "district_name": district,
                "villages": [village_claim_data.model_dump()]
            })
            
    return fra_areas

