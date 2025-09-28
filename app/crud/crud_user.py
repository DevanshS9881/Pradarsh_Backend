from sqlalchemy.orm import Session
from app.core.security import get_password_hash
from app.models import db_models
from app.schemas import schemas

def get_user_by_email(db: Session, email: str):
    """
    Retrieves a single user from the database by their email address.
    """
    return db.query(db_models.User).filter(db_models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    """
    Creates a new public user in the database.
    """
    hashed_password = get_password_hash(user.password)
    db_user = db_models.User(
        email=user.email,
        full_name=user.full_name,
        hashed_password=hashed_password,
        mobile_number=user.mobile_number,
        claimant_id=user.claimant_id,
        is_official=False,
        is_superuser=False
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def create_official_user(db: Session, user: schemas.OfficialCreate, is_superuser: bool = False):
    """
    Creates a new official (or superuser) in the database.
    """
    hashed_password = get_password_hash(user.password)
    db_user = db_models.User(
        email=user.email,
        full_name=user.full_name,
        hashed_password=hashed_password,
        is_official=True,
        is_superuser=is_superuser,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user
