import os
from pathlib import Path
from dotenv import load_dotenv


# ==================================================
# PROJECT DIRECTORY
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")


# ==================================================
# PROJECT DIRECTORIES
# ==================================================

DATA_DIR = BASE_DIR / "data"
AUTH_DIR = BASE_DIR / "auth"

DATA_DIR.mkdir(exist_ok=True)
AUTH_DIR.mkdir(exist_ok=True)


# ==================================================
# CSV FILE PATHS
# ==================================================

SPOTIFY_SONGS_FILE = DATA_DIR / "spotify_songs.csv"
MATCHED_SONGS_FILE = DATA_DIR / "matched_songs.csv"
UNMATCHED_SONGS_FILE = DATA_DIR / "unmatched_songs.csv"
TRANSFER_REPORT_FILE = DATA_DIR / "transfer_report.csv"


# ==================================================
# AUTHENTICATION
# ==================================================

YT_AUTH_FILE = AUTH_DIR / "browser.json"

SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI")


# ==================================================
# PRIMARY MATCHING SETTINGS
# ==================================================

MATCH_THRESHOLD = 90


# ==================================================
# FALLBACK MATCHING SETTINGS
# ==================================================

FALLBACK_MATCH_THRESHOLD = 90
FALLBACK_SEARCH_LIMIT = 20


# ==================================================
# TRANSFER SETTINGS
# ==================================================

REQUEST_DELAY = 3.0

# Keep True to prevent accidental live transfers.
DRY_RUN = True