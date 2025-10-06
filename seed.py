import logging
from datetime import date, timedelta
from sqlalchemy.orm import Session
from shapely.geometry import shape

# Updated imports to reflect the new project structure
from app.database import SessionLocal, engine
from app.models import db_models
from app.schemas import schemas
from app.crud import crud_user, crud_claim, crud_dss, crud_assets
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_database():
    """
    Wipes and populates the database with a consistent set of dummy data,
    including detailed IFR/CFR forms, a sample analysis report, and the
    initial superuser.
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
            schemas.GovtSchemeCreate(scheme_name="Jal Jeevan Mission", description="Provides access to safe and adequate drinking water.", eligibility_rules={"lacks_asset": "WATER_BODY"}),
            schemas.GovtSchemeCreate(scheme_name="MGNREGA", description="Guaranteed 100 days of wage employment.", eligibility_rules={"claim_status": "GRANTED"}),
        ]
        
        for scheme_data in schemes_data:
            crud_dss.create_scheme(db, scheme=scheme_data)

        # --- Create Claimants ---
        logger.info("Creating Claimants...")
        claimants_data = [
            schemas.ClaimantCreate(claimant_name="Smt. Radha Murmu", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543210"),
            schemas.ClaimantCreate(claimant_name="Pipalpadar Gram Sabha", claimant_type="COMMUNITY", village_id=101, mobile_number=None),
        ]

        created_claimants = {}
        for claimant_data in claimants_data:
            db_claimant = crud_claim.create_claimant(db, claimant=claimant_data)
            created_claimants[claimant_data.claimant_name] = db_claimant
        
        # --- Create FRA Claims with new form_details and document_url ---
        logger.info("Creating FRA Claims...")
        
        # 1. Create an IFR Claim for Smt. Radha Murmu
        ifr_form = schemas.IFRFormDetails(
            parent_name="Shri. Gopal Murmu",
            address="Village Pipalpadar, Kalahandi",
            gram_panchayat="Pipalpadar",
            tehsil="Bhawanipatna",
            district="Kalahandi",
            is_scheduled_tribe=True,
            is_other_traditional_forest_dweller=False
        )
        claim1 = schemas.ClaimCreate(
            claimant_id=created_claimants["Smt. Radha Murmu"].claimant_id,
            claim_type="IFR",
            status="GRANTED",
            claimed_area_acres=4.5,
            filing_date=date(2018, 6, 15),
            plot_geometry={"type": "Polygon", "coordinates": [[[83.92, 20.93], [83.93, 20.93], [83.93, 20.92], [83.92, 20.92], [83.92, 20.93]]]},
            document_url="https://yqmgimzumbmkyncknvvx.supabase.co/storage/v1/object/public/claim-documents/doc_radha_murmu.pdf",
            form_details=ifr_form
        )
        # We need the created claim object to get its ID for the analysis report
        created_claim_1 = crud_claim.create_claim(db, claim=claim1)

        # 2. Create a CFR Claim for Pipalpadar Gram Sabha
        cfr_form = schemas.CFRFormDetails(
            is_fdst_community=True,
            is_otfd_community=False,
            gram_panchayat="Pipalpadar",
            tehsil="Bhawanipatna",
            district="Kalahandi"
        )
        claim2 = schemas.ClaimCreate(
            claimant_id=created_claimants["Pipalpadar Gram Sabha"].claimant_id,
            claim_type="CFR",
            status="GRANTED",
            claimed_area_acres=250.0,
            filing_date=date(2019, 1, 10),
            plot_geometry={"type": "Polygon", "coordinates": [[[83.90, 20.95], [84.0, 20.95], [84.0, 20.90], [83.90, 20.90], [83.90, 20.95]]]},
            document_url="https://yqmgimzumbmkyncknvvx.supabase.co/storage/v1/object/public/claim-documents/doc_pipalpadar_sabha.pdf",
            form_details=cfr_form
        )
        crud_claim.create_claim(db, claim=claim2)


        # --- NEW: Create a sample Analysis Report for the first claim ---
        logger.info("Creating a sample Analysis Report for Claim ID 1...")
        report_data = schemas.AnalysisReportCreate(
            claim_id=created_claim_1.claim_id, # Link to the claim we just created
            analysis_date=date.today() - timedelta(days=10),
            forest_percentage=72.5,
            water_percentage=8.2,
            total_area_acres=4.5,
            gee_map_id="example-map-id-12345",
            gee_map_token="example-token-for-map-tiles-abcde"
        )
        crud_assets.create_analysis_report(db, report=report_data)
        logger.info("Sample report created successfully.")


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

