from sqlalchemy import create_engine, Column, Integer, String, Float, Date, ForeignKey, JSON
from sqlalchemy.orm import relationship, declarative_base
from geoalchemy2 import Geometry

Base = declarative_base()

# This is the association table for the many-to-many relationship
# between claims and schemes, via the recommendations table.
class DSSRecommendation(Base):
    __tablename__ = 'dss_recommendations'
    recommendation_id = Column(Integer, primary_key=True, index=True)
    claim_id = Column(Integer, ForeignKey('fra_claims.claim_id'))
    scheme_id = Column(Integer, ForeignKey('govt_schemes.scheme_id'))
    reasoning = Column(String)
    
    # Relationships to the parent tables
    claim = relationship("Claim", back_populates="recommendations")
    scheme = relationship("GovtScheme", back_populates="recommendations")

class Claimant(Base):
    __tablename__ = 'claimants'
    claimant_id = Column(Integer, primary_key=True, index=True)
    claimant_name = Column(String, index=True)
    claimant_type = Column(String)
    village_id = Column(Integer) # In a real app, this would be a foreign key to a 'villages' table

    claims = relationship("Claim", back_populates="claimant")

class Claim(Base):
    __tablename__ = 'fra_claims'
    claim_id = Column(Integer, primary_key=True, index=True)
    claimant_id = Column(Integer, ForeignKey('claimants.claimant_id'))
    claim_type = Column(String)
    status = Column(String, index=True)
    claimed_area_acres = Column(Float)
    filing_date = Column(Date)
    plot_geometry = Column(Geometry('POLYGON', srid=4326))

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

