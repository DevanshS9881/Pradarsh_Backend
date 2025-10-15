# In app/core/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    This class reads environment variables from the .env file.
    Pydantic automatically matches the variable names.
    """
    # Define all variables that MUST be in your .env file
    DATABASE_URL: str
    SECRET_KEY: str
    FIRST_SUPERUSER_EMAIL: str
    FIRST_SUPERUSER_PASSWORD: str
    GEMINI_API_KEY: str

    # These variables can have default values
    ALGORITHM: str = "HS260" # Corrected Algorithm Name
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # This tells Pydantic to find and read from a file named '.env'
    model_config = SettingsConfigDict(env_file='.env', case_sensitive=True)

# Create a single, reusable instance of the settings for your app to use
settings = Settings()