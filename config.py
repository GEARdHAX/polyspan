import os

from services.envfile import load_env

# Reads `.env` (or the file named by POLYSPAN_ENV_FILE, e.g. `.env.dev`). Defaults below are the SAFE ones:
# nothing is sent unless DRY_RUN=false AND ENABLE_EMAIL_SENDING=true are both set explicitly.
load_env()

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
GOOGLE_CREDENTIALS_FILE = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GMAIL_TOKEN_FILE = os.getenv("GMAIL_TOKEN_FILE", "token.json")
RESUME_PATH = os.getenv("RESUME_PATH", "assets/resume.pdf")
# Folder with YOUR templates (git-ignored). Start from the neutral samples in templates/examples/.
TEMPLATES_DIR = os.getenv("TEMPLATES_DIR", "templates")

# Safety locks
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
ENABLE_EMAIL_SENDING = os.getenv("ENABLE_EMAIL_SENDING", "false").lower() == "true"
