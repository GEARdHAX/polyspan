import os

from services.envfile import load_env
from services.paths import resolve

# Reads `.env` (or the file named by POLYSPAN_ENV_FILE, e.g. `.env.dev`). Defaults below are the SAFE ones:
# nothing is sent unless DRY_RUN=false AND ENABLE_EMAIL_SENDING=true are both set explicitly.
load_env()

GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID")
# Relative paths are resolved against the Polyspan home (services/paths.py), not the working directory.
GOOGLE_CREDENTIALS_FILE = resolve(os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json"))
GMAIL_TOKEN_FILE = resolve(os.getenv("GMAIL_TOKEN_FILE", "token.json"))
RESUME_PATH = resolve(os.getenv("RESUME_PATH", "assets/resume.pdf"))
# Folder with YOUR templates (git-ignored). Start from the neutral samples in templates/examples/.
TEMPLATES_DIR = resolve(os.getenv("TEMPLATES_DIR", "templates"))

# Safety locks
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
ENABLE_EMAIL_SENDING = os.getenv("ENABLE_EMAIL_SENDING", "false").lower() == "true"

# Optional sending window (services/send_window.py). Both empty = no restriction. It never opens the locks above.
SEND_WINDOW = os.getenv("SEND_WINDOW", "")
SEND_TIMEZONE = os.getenv("SEND_TIMEZONE", "")
