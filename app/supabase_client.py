from supabase import create_client, Client
from .core.config import settings

# Initialize the Supabase client
url: str = settings.SUPABASE_URL
key: str = settings.SUPABASE_KEY
supabase: Client = create_client(url, key)

print("Supabase client initialized.")
