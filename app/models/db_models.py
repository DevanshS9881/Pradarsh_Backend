from sqlalchemy import create_engine, Column, Integer, String, Float, Date, ForeignKey, JSON, Boolean
from sqlalchemy.orm import relationship, declarative_base
from geoalchemy2 import Geometry

Base = declarative_base()

# --- User Model for Authentication ---
class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, index=True, nullable=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    mobile_number = Column(String, unique=True, nullable=True)
    is_official = Column(Boolean(), default=False)
    is_superuser = Column(Boolean(), default=False)

    claimant_id = Column(Integer, ForeignKey('claimants.claimant_id'), nullable=True)
    claimant = relationship("Claimant", back_populates="user")

# --- Existing Models ---

class DSSRecommendation(Base):
    __tablename__ = 'dss_recommendations'
    recommendation_id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey('fra_claims.claim_id'))
    scheme_id = Column(Integer, ForeignKey('govt_schemes.scheme_id'))
    reasoning = Column(String)

    claim = relationship("Claim", back_populates="recommendations")
    scheme = relationship("GovtScheme", back_populates="recommendations")

class Claimant(Base):
    __tablename__ = 'claimants'
    claimant_id = Column(Integer, primary_key=True, index=True)
    claimant_name = Column(String, index=True)
    claimant_type = Column(String)
    village_id = Column(Integer)
    mobile_number = Column(String, unique=True, nullable=True)

    # --- LOCATION FIELD REMOVED FROM HERE --- 🗑️

    # Relationship to associated claims
    claims = relationship("Claim", back_populates="claimant")
    
    # Relationship to the user account
    user = relationship("User", back_populates="claimant", uselist=False)

class Claim(Base):
    __tablename__ = 'fra_claims'
    claim_id = Column(Integer, primary_key=True, index=True)
    claimant_id = Column(Integer, ForeignKey('claimants.claimant_id'))
    claim_type = Column(String)
    status = Column(String, index=True)
    claimed_area_acres = Column(Float)
    filing_date = Column(Date)
    plot_geometry = Column(Geometry('POLYGON', srid=4326))

    # --- LOCATION FIELD ADDED HERE --- 🗺️
    # This stores the representative point (lat/lon) for the claim area.
    location = Column(Geometry('POINT', srid=4326), nullable=True)

    claimant = relationship("Claimant", back_populates="claims")
    recommendations = relationship("DSSRecommendation", back_populates="claim")

class GeoAsset(Base):
    __tablename__ = 'geo_assets'
    asset_id = Column(Integer, primary_key=True, index=True)
    asset_type = Column(String, index=True)
    asset_geometry = Column(Geometry('POLYGON', srid=4326))

class GovtScheme(Base):
    __tablename__ = 'govt_schemes'
    scheme_id = Column(Integer, primary_key=True, index=True)
    scheme_name = Column(String, unique=True, index=True)
    description = Column(String)
    eligibility_rules = Column(JSON)

    recommendations = relationship("DSSRecommendation", back_populates="scheme")