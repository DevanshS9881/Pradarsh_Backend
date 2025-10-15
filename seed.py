import logging
from datetime import date
from sqlalchemy.orm import Session
from shapely.geometry import shape, Point, Polygon
from geoalchemy2.shape import from_shape

# CORRECTED IMPORTS
from app.database import SessionLocal, engine
from app.models import db_models
from app.models.db_models import Base
from app.schemas import schemas
from app.crud import crud_user
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_database():
    """
    Wipes and populates the database with claims having specific locations.
    """
    db = SessionLocal()

    try:
        # --- Drop and Recreate all tables ---
        logger.info("Dropping all tables...")
        Base.metadata.drop_all(bind=engine)
        logger.info("Tables dropped successfully.")
        
        logger.info("Creating all tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("Tables created successfully.")


        # --- Create 12 Government Schemes with Rainfall Rules ---
        logger.info("Creating Government Schemes...")
        schemes_data = [
            schemas.GovtSchemeCreate(scheme_name="Emergency Drought Relief", description="Immediate support for communities in areas with critically low average rainfall.", eligibility_rules={"max_average_daily_rainfall_mm": 2.0, "claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="Water Conservation Initiative", description="Grant for building check dams and rainwater harvesting structures in water-stressed regions.", eligibility_rules={"claimant_type": "COMMUNITY", "max_average_daily_rainfall_mm": 4.0}),
            schemas.GovtSchemeCreate(scheme_name="MGNREGA", description="Guaranteed 100 days of wage employment, prioritized in low-rainfall areas.", eligibility_rules={"claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="Van Dhan Vikas Yojana (NTFP Support)", description="Establishes community centers for processing Non-Timber Forest Produce.", eligibility_rules={"claim_type": "CFR", "claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="Pradhan Mantri Van Awas Yojana", description="Financial assistance for constructing a permanent house.", eligibility_rules={"claim_type": "IFR", "claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="Solar Energy for Forest Hamlets", description="Provides subsidized solar panel systems.", eligibility_rules={"claimant_type": "INDIVIDUAL"}),
            schemas.GovtSchemeCreate(scheme_name="Urgent Support for Pending Claims", description="Provides interim support and legal aid for claimants with pending cases.", eligibility_rules={"claim_status": "PENDING"}),
            schemas.GovtSchemeCreate(scheme_name="Community Reforestation Initiative", description="A grant for communities to lead reforestation projects.", eligibility_rules={"claimant_type": "COMMUNITY", "claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="FRA Legal Aid Initiative", description="Provides free legal support for filing and defending claims.", eligibility_rules={"claim_status": "PENDING"}),
            schemas.GovtSchemeCreate(scheme_name="Support for Rejected Claims", description="Provides guidance and support for re-filing rejected claims.", eligibility_rules={"claim_status": "REJECTED"}),
            schemas.GovtSchemeCreate(scheme_name="Organic Farming Transition Support", description="Provides seeds and training to transition to organic farming in areas with adequate rainfall.", eligibility_rules={"claim_type": "IFR", "claim_status": "GRANTED", "min_average_daily_rainfall_mm": 4.5}),
            schemas.GovtSchemeCreate(scheme_name="Eco-Tourism Guide Training", description="Trains local youth as nature guides.", eligibility_rules={"claim_type": "IFR"})
        ]
        
        for scheme in schemes_data:
            db_scheme = db_models.GovtScheme(**scheme.model_dump())
            db.add(db_scheme)
        db.commit()


        # --- Create Claimants (WITHOUT location) ---
        logger.info("Creating Claimants...")
        claimants_data = [
            schemas.ClaimantCreate(claimant_name="Smt. Radha Murmu", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543210"),
            schemas.ClaimantCreate(claimant_name="Shri. Mangal Singh", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543211"),
            schemas.ClaimantCreate(claimant_name="Pipalpadar Gram Sabha", claimant_type="COMMUNITY", village_id=101, mobile_number=None),
            schemas.ClaimantCreate(claimant_name="Shri. Debendra Naik", claimant_type="INDIVIDUAL", village_id=102, mobile_number="9876543212")
        ]

        created_claimants = {}
        for claimant_in in claimants_data:
            # Location logic is removed from here
            db_claimant = db_models.Claimant(**claimant_in.model_dump())
            db.add(db_claimant)
            db.commit()
            db.refresh(db_claimant)
            created_claimants[claimant_in.claimant_name] = db_claimant

        # --- Create FRA Claims (WITH location) ---
        logger.info("Creating FRA Claims...")
        poly = Polygon([(83.92, 20.93), (83.93, 20.93), (83.93, 20.92), (83.92, 20.92), (83.92, 20.93)])
        wkt_geometry = from_shape(poly, srid=4326)
        
        claims_to_create = [
            {"claimant_id": created_claimants["Smt. Radha Murmu"].claimant_id, "type": "IFR", "status": "GRANTED", "area": 4.5, "date": date(2018, 6, 15), "location": [87.31, 23.55]},
            {"claimant_id": created_claimants["Shri. Mangal Singh"].claimant_id, "type": "IFR", "status": "PENDING", "area": 3.2, "date": date(2020, 2, 20), "location": [88.36, 22.57]},
            {"claimant_id": created_claimants["Pipalpadar Gram Sabha"].claimant_id, "type": "CFR", "status": "GRANTED", "area": 250.0, "date": date(2019, 1, 10), "location": [87.35, 23.52]},
            {"claimant_id": created_claimants["Shri. Debendra Naik"].claimant_id, "type": "IFR", "status": "REJECTED", "area": 5.0, "date": date(2017, 11, 5), "location": [87.28, 23.53]}
        ]

        for claim_data in claims_to_create:
            location_wkt = None
            if claim_data["location"]:
                point = Point(claim_data["location"][0], claim_data["location"][1])
                location_wkt = from_shape(point, srid=4326)

            db_claim = db_models.Claim(
                claimant_id=claim_data["claimant_id"],
                claim_type=claim_data["type"],
                status=claim_data["status"],
                claimed_area_acres=claim_data["area"],
                filing_date=claim_data["date"],
                plot_geometry=wkt_geometry,
                location=location_wkt  # Save the location to the Claim object
            )
            db.add(db_claim)
        db.commit()
        
        # --- Create Initial Superuser ---
        logger.info("Creating first superuser")
        user = crud_user.get_user_by_email(db, email=settings.FIRST_SUPERUSER_EMAIL)
        if not user:
            user_in = schemas.OfficialCreate(
                email=settings.FIRST_SUPERUSER_EMAIL,
                password=settings.FIRST_SUPERUSER_PASSWORD,
                full_name="Initial Admin"
            )
            crud_user.create_official_user(db, user=user_in, is_superuser=True)
            logger.info("First superuser created")
        else:
            logger.info("First superuser already exists")

        logger.info("\nDatabase seeding completed successfully!")

    except Exception as e:
        logger.error(f"An error occurred during seeding: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()