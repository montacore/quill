"""Environment + integration config."""
import os
from pathlib import Path
from dotenv import load_dotenv
import resend

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]

RESEND_API_KEY = os.environ.get("RESEND_API_KEY")
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "onboarding@resend.dev")
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY")

CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*").split(",")

# Configure Resend SDK once at import.
resend.api_key = RESEND_API_KEY
