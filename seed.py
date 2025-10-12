import logging
from datetime import date
from sqlalchemy.orm import Session

# Updated imports for the new structure
from app.database import SessionLocal, engine
from app.models import db_models
from app.schemas import schemas
from app.crud import crud_user, crud_claim, crud_dss
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_database():
    """
    Wipes and populates the database with a consistent set of dummy data,
    including multiple claims per village to test grouping logic.
    """
    db = SessionLocal()

    try:
        # --- Drop and Recreate all tables to ensure schema is up-to-date ---
        logger.info("Dropping all tables...")
        db_models.Base.metadata.drop_all(bind=engine)
        logger.info("Tables dropped successfully.")
        
        logger.info("Creating all tables...")
        db_models.Base.metadata.create_all(bind=engine)
        logger.info("Tables created successfully.")


        # --- Create Government Schemes ---
        logger.info("Creating Government Schemes...")
        schemes_data = [
            schemas.GovtSchemeCreate(scheme_name="PM-KISAN", description="Direct income support for farmers.", eligibility_rules={"claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="MGNREGA", description="Guaranteed 100 days of wage employment.", eligibility_rules={"claim_status": "GRANTED"}),
        ]
        
        for scheme_data in schemes_data:
            crud_dss.create_scheme(db, scheme=scheme_data)

        # --- Create Claimants ---
        logger.info("Creating Claimants...")
        claimants_data = [
            schemas.ClaimantCreate(claimant_name="Priya Deshmukh", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543210"),
            schemas.ClaimantCreate(claimant_name="Andal Gram Panchayat", claimant_type="COMMUNITY", village_id=105, mobile_number=None),
            schemas.ClaimantCreate(claimant_name="Suresh Murmu", claimant_type="INDIVIDUAL", village_id=212, mobile_number="9876543211"),
            # --- NEW: Added another claimant for Raniganj village ---
            schemas.ClaimantCreate(claimant_name="Amit Roy", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543215"),
        ]

        created_claimants = {}
        for claimant_data in claimants_data:
            db_claimant = crud_claim.create_claimant(db, claimant=claimant_data)
            created_claimants[claimant_data.claimant_name] = db_claimant
        
        # --- Create FRA Claims with new form_details, state, and document_url ---
        logger.info("Creating FRA Claims...")
        
        # --- West Bengal Claims ---
        ifr_details_wb1 = schemas.IFRFormDetails(
            parent_name="Anil Deshmukh", address="Raniganj, Asansol", village="Raniganj",
            gram_panchayat="Raniganj GP", tehsil="Asansol Sadar", district="Paschim Bardhaman",
            is_scheduled_tribe=True, is_other_traditional_forest_dweller=False
        )
        claim1 = schemas.ClaimCreate(
            claimant_id=created_claimants["Priya Deshmukh"].claimant_id, claim_type="IFR", status="GRANTED",
            claimed_area_acres=4.5, filing_date=date(2020, 1, 15), state="West Bengal",
            plot_geometry={"type": "Polygon", "coordinates": [[[87.12, 23.61], [87.14, 23.62], [87.15, 23.60], [87.13, 23.59], [87.12, 23.61]]]},
            document_url="https://example.com/docs/claim1.pdf", form_details=ifr_details_wb1
        )
        crud_claim.create_claim(db, claim=claim1)

        # --- NEW: Add a second claim for the same village (Raniganj) ---
        ifr_details_wb2 = schemas.IFRFormDetails(
            parent_name="Bimal Roy", address="Raniganj, Asansol", village="Raniganj",
            gram_panchayat="Raniganj GP", tehsil="Asansol Sadar", district="Paschim Bardhaman",
            is_scheduled_tribe=False, is_other_traditional_forest_dweller=True
        )
        claim_wb2 = schemas.ClaimCreate(
            claimant_id=created_claimants["Amit Roy"].claimant_id, claim_type="IFR", status="PENDING",
            claimed_area_acres=3.0, filing_date=date(2022, 11, 30), state="West Bengal",
            plot_geometry={"type": "Polygon", "coordinates": [[[87.125, 23.615], [87.145, 23.625], [87.155, 23.605], [87.135, 23.595], [87.125, 23.615]]]},
            document_url="https://example.com/docs/claim_wb2.pdf", form_details=ifr_details_wb2
        )
        crud_claim.create_claim(db, claim=claim_wb2)

        cfr_details_wb1 = schemas.CFRFormDetails(
            village="Andal", gram_panchayat="Andal GP", tehsil="Durgapur", district="Paschim Bardhaman",
            is_fdst_community=True, is_otfd_community=False,
        )
        claim2 = schemas.ClaimCreate(
            claimant_id=created_claimants["Andal Gram Panchayat"].claimant_id, claim_type="CFR", status="PENDING",
            claimed_area_acres=15.2, filing_date=date(2021, 8, 22), state="West Bengal",
            plot_geometry={"type": "Polygon", "coordinates": [[[87.20, 23.58], [87.22, 23.60], [87.23, 23.57], [87.21, 23.56], [87.20, 23.58]]]},
            document_url="https://example.com/docs/claim2.pdf", form_details=cfr_details_wb1
        )
        crud_claim.create_claim(db, claim=claim2)
        
        # --- Odisha Claim ---
        ifr_details_od1 = schemas.IFRFormDetails(
            parent_name="Gopal Murmu", address="Khatra, Bankura", village="Khatra",
            gram_panchayat="Khatra GP", tehsil="Khatra", district="Bankura",
            is_scheduled_tribe=True, is_other_traditional_forest_dweller=False
        )
        claim3 = schemas.ClaimCreate(
            claimant_id=created_claimants["Suresh Murmu"].claimant_id, claim_type="IFR", status="GRANTED",
            claimed_area_acres=3.8, filing_date=date(2019, 5, 20), state="Odisha",
            plot_geometry={"type": "Polygon", "coordinates": [[[86.85, 22.98], [86.87, 22.99], [86.88, 22.97], [86.86, 22.96], [86.85, 22.98]]]},
            document_url="https://example.com/docs/claim3.pdf", form_details=ifr_details_od1
        )
        crud_claim.create_claim(db, claim=claim3)


        # --- Create Initial Superuser ---
        logger.info("Creating first superuser...")
        user = crud_user.get_user_by_email(db, email=settings.FIRST_SUPERUSER_EMAIL)
        if not user:
            user_in = schemas.OfficialCreate(
                email=settings.FIRST_SUPERUSER_EMAIL,
                password=settings.FIRST_SUPERUSER_PASSWORD,
                full_name="Initial Admin"
            )
            crud_user.create_official_user(db, user=user_in, is_superuser=True)
            logger.info("First superuser created.")
        else:
            logger.info("First superuser already exists.")

        logger.info("\nDatabase seeding completed successfully!")

    except Exception as e:
        logger.error(f"An error occurred during seeding: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()

