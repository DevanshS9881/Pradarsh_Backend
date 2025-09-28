import logging
from datetime import date
from sqlalchemy.orm import Session
from shapely.geometry import shape

# Updated imports for the new structure
from app.database import SessionLocal, engine
from app.models import db_models
from app.schemas import schemas
from app.crud import crud_user
from app.core.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_database():
    """
    Wipes and populates the database with a consistent set of dummy data,
    including the initial superuser.
    """
    db = SessionLocal()

    try:
        # --- Drop and Recreate all tables ---
        logger.info("Dropping all tables...")
        db_models.Base.metadata.drop_all(bind=engine)
        logger.info("Tables dropped successfully.")
        
        logger.info("Creating all tables...")
        db_models.Base.metadata.create_all(bind=engine)
        logger.info("Tables created successfully.")


        # --- Create Government Schemes ---
        logger.info("Creating Government Schemes...")
        schemes_data = [
            schemas.GovtSchemeCreate(scheme_name="PM-KISAN", description="Direct income support for farmers.", eligibility_rules={"claim_status": "GRANTED", "has_agri_land": True}),
            schemas.GovtSchemeCreate(scheme_name="Jal Jeevan Mission", description="Provides access to safe and adequate drinking water.", eligibility_rules={"lacks_water_source": True}),
            schemas.GovtSchemeCreate(scheme_name="MGNREGA", description="Guaranteed 100 days of wage employment.", eligibility_rules={"claim_status": "GRANTED"}),
            schemas.GovtSchemeCreate(scheme_name="DAJGUA", description="Development and welfare schemes for tribal groups.", eligibility_rules={"claimant_type": "INDIVIDUAL"})
        ]
        
        created_schemes = {}
        for scheme in schemes_data:
            db_scheme = db_models.GovtScheme(**scheme.model_dump())
            db.add(db_scheme)
            db.commit()
            db.refresh(db_scheme)
            created_schemes[scheme.scheme_name] = db_scheme

        # --- Create Claimants ---
        logger.info("Creating Claimants...")
        claimants_data = [
            schemas.ClaimantCreate(claimant_name="Smt. Radha Murmu", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543210"),
            schemas.ClaimantCreate(claimant_name="Shri. Mangal Singh", claimant_type="INDIVIDUAL", village_id=101, mobile_number="9876543211"),
            schemas.ClaimantCreate(claimant_name="Pipalpadar Gram Sabha", claimant_type="COMMUNITY", village_id=101, mobile_number=None),
            schemas.ClaimantCreate(claimant_name="Shri. Debendra Naik", claimant_type="INDIVIDUAL", village_id=102, mobile_number="9876543212")
        ]

        created_claimants = {}
        for claimant in claimants_data:
            db_claimant = db_models.Claimant(**claimant.model_dump())
            db.add(db_claimant)
            db.commit()
            db.refresh(db_claimant)
            created_claimants[claimant.claimant_name] = db_claimant

        # --- Create FRA Claims ---
        logger.info("Creating FRA Claims...")
        claims_data = [
            schemas.ClaimCreate(claimant_id=created_claimants["Smt. Radha Murmu"].claimant_id, claim_type="IFR", status="GRANTED", claimed_area_acres=4.5, filing_date=date(2018, 6, 15), plot_geometry={"type": "Polygon", "coordinates": [[[83.9245, 20.9333], [83.9265, 20.9333], [83.9265, 20.9313], [83.9245, 20.9313], [83.9245, 20.9333]]]}),
            schemas.ClaimCreate(claimant_id=created_claimants["Shri. Mangal Singh"].claimant_id, claim_type="IFR", status="PENDING", claimed_area_acres=3.2, filing_date=date(2020, 2, 20), plot_geometry={"type": "Polygon", "coordinates": [[[83.9270, 20.9340], [83.9290, 20.9340], [83.9290, 20.9320], [83.9270, 20.9320], [83.9270, 20.9340]]]}),
            schemas.ClaimCreate(claimant_id=created_claimants["Pipalpadar Gram Sabha"].claimant_id, claim_type="CFR", status="GRANTED", claimed_area_acres=250.0, filing_date=date(2019, 1, 10), plot_geometry={"type": "Polygon", "coordinates": [[[83.9200, 20.9400], [83.9400, 20.9400], [83.9400, 20.9200], [83.9200, 20.9200], [83.9200, 20.9400]]]}),
            schemas.ClaimCreate(claimant_id=created_claimants["Shri. Debendra Naik"].claimant_id, claim_type="IFR", status="REJECTED", claimed_area_acres=5.0, filing_date=date(2017, 11, 5), plot_geometry={"type": "Polygon", "coordinates": [[[83.9300, 20.9355], [83.9320, 20.9355], [83.9320, 20.9335], [83.9300, 20.9335], [83.9300, 20.9355]]]})
        ]

        created_claims = {}
        for claim in claims_data:
            plot_shape = shape(claim.plot_geometry.model_dump())
            wkt_geometry = f'SRID=4326;{plot_shape.wkt}'
            db_claim = db_models.Claim(
                claimant_id=claim.claimant_id, claim_type=claim.claim_type, status=claim.status, 
                claimed_area_acres=claim.claimed_area_acres, filing_date=claim.filing_date, 
                plot_geometry=wkt_geometry
            )
            db.add(db_claim)
            db.commit()
            db.refresh(db_claim)
            created_claims[db_claim.claim_id] = db_claim

        # --- Create GeoAssets ---
        logger.info("Creating GeoAssets...")
        assets_data = [
            schemas.GeoAssetCreate(asset_type="WATER_BODY", asset_geometry={"type": "Polygon", "coordinates": [[[83.928, 20.931], [83.929, 20.931], [83.929, 20.930], [83.928, 20.930], [83.928, 20.931]]]}),
            schemas.GeoAssetCreate(asset_type="AGRICULTURAL_LAND", asset_geometry={"type": "Polygon", "coordinates": [[[83.9245, 20.9333], [83.9265, 20.9333], [83.9265, 20.9313], [83.9245, 20.9313], [83.9245, 20.9333]]]})
        ]
        
        for asset in assets_data:
            asset_shape = shape(asset.asset_geometry.model_dump())
            wkt_geometry = f'SRID=4326;{asset_shape.wkt}'
            db_asset = db_models.GeoAsset(
                asset_type=asset.asset_type,
                asset_geometry=wkt_geometry,
                
            )
            db.add(db_asset)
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

