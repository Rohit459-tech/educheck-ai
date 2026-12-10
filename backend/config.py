import os
import re
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent

# backend/.env is the key file. .env.txt is included because Windows Notepad
# saves a file named ".env" as ".env.txt". Existing values are not overwritten.
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env.txt")
load_dotenv(ROOT_DIR / ".env")

# Render's disk is temporary unless a persistent disk is mounted.
# Set these when a disk is attached, for example:
# DATABASE_PATH=/var/data/educheck.db
# UPLOAD_DIR=/var/data/uploads
_upload_override = os.getenv("UPLOAD_DIR", "").strip()
_database_override = os.getenv("DATABASE_PATH", "").strip()
UPLOAD_DIR = Path(_upload_override) if _upload_override else ROOT_DIR / "uploads"
if _database_override:
    DB_PATH = Path(_database_override)
    DATABASE_DIR = DB_PATH.parent
else:
    DATABASE_DIR = ROOT_DIR / "database"
    DB_PATH = DATABASE_DIR / "educheck.db"

JWT_SECRET = os.getenv("JWT_SECRET", "dev-educheck-secret-change-me")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf"}
SIMILARITY_FLAG_PERCENT = 70


def cors_origins():
    """Local Vite plus the deployed Vercel site.

    CORS_ORIGINS is a comma-separated list of exact website origins, such as
    https://educheck-ai.vercel.app. Preview URLs on vercel.app are allowed so
    the first Vercel deployment can call the API before that name is known.
    """
    origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    for item in os.getenv("CORS_ORIGINS", "").split(","):
        origin = item.strip().rstrip("/")
        if origin and origin not in origins:
            origins.append(origin)
    origins.append(re.compile(r"https://[\w.-]+\.vercel\.app$"))
    return origins
