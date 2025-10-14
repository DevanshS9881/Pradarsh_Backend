import os
from typing import Optional
from dotenv import load_dotenv
from pydantic import BaseModel
from google.cloud import documentai

# --- Load environment variables ---
load_dotenv()
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

# --- Configuration (Ensure GCP_PROCESSOR_ID is for your Form Parser) ---
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
GCP_LOCATION = os.getenv("GCP_LOCATION")  # e.g., 'us' or 'eu'
GCP_PROCESSOR_ID = os.getenv("GCP_PROCESSOR_ID")


# --- Define Pydantic model for the structured form data ---
class FormDetails(BaseModel):
    claimant_name: Optional[str] = None
    spouse_name: Optional[str] = None
    parent_name: Optional[str] = None
    address: Optional[str] = None
    village: Optional[str] = None
    gram_panchayat: Optional[str] = None
    tehsil: Optional[str] = None
    district: Optional[str] = None
    is_scheduled_tribe: bool = False
    is_other_traditional_forest_dweller: bool = False
    evidence_in_support: Optional[str] = None


# --- Perform OCR with Document AI ---
def perform_ocr(file_content: bytes, mime_type: str) -> documentai.Document:
    """Sends the uploaded document to Google Document AI."""
    opts = {"api_endpoint": f"{GCP_LOCATION}-documentai.googleapis.com"}
    client = documentai.DocumentProcessorServiceClient(client_options=opts)

    name = client.processor_path(GCP_PROJECT_ID, GCP_LOCATION, GCP_PROCESSOR_ID)

    raw_document = documentai.RawDocument(content=file_content, mime_type=mime_type)
    request = documentai.ProcessRequest(name=name, raw_document=raw_document)

    result = client.process_document(request=request)
    return result.document


# --- Extract relevant fields into structured response ---
def parse_form_text(document: documentai.Document) -> FormDetails:
    """
    Parses the Document AI 'Form Parser' response into the FormDetails model.
    """
    fields = {}
    print("--- DEBUG: Entities Detected by Form Parser ---")
    for entity in document.entities:
        # For the Form Parser, entity.type_ is the detected field name (the label)
        # and entity.mention_text is the detected value.
        key = entity.type_.replace(":", "").replace("\n", " ").strip()
        value = entity.mention_text.replace("\n", " ").strip()
        fields[key] = value
        
        # This print statement is essential for debugging.
        # It shows you the exact keys the Form Parser is identifying.
        print(f"Key: '{key}' | Value: '{value}'")
    print("-------------------------------------------------")

    # --- Create FormDetails instance by looking up keys from the form ---
    # NOTE: These string keys MUST EXACTLY MATCH the keys printed in the debug output.
    # If Document AI reads "Name of father/mother" (no space), you must update it here.
    return FormDetails(
        claimant_name=fields.get("Name of the claimant (s)"),
        spouse_name=fields.get("Name of the spouse"),
        parent_name=fields.get("Name of father/ mother"),
        address=fields.get("Address"),
        village=fields.get("Village"),
        gram_panchayat=fields.get("Gram Panchayat"),
        tehsil=fields.get("Tehsil/ Taluka"),
        district=fields.get("District"),
        
        # For checkboxes, the Form Parser often identifies the label as the key
        # and the selected option ('Yes'/'No') as the value.
        is_scheduled_tribe="yes" in fields.get("Scheduled Tribe", "").lower(),
        is_other_traditional_forest_dweller="yes" in fields.get("Other Traditional Forest Dweller", "").lower(),
        
        evidence_in_support=fields.get("Evidence in support")
    )

