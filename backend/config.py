"""All settings, read once from backend/.env"""
import os
from pathlib import Path

from dotenv import load_dotenv

from seed_data import REFERENCE_DATE

load_dotenv(Path(__file__).parent / ".env", override=True)

MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DB = os.getenv("MONGODB_DB", "ordex_db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = "gemini-3.5-flash-lite"