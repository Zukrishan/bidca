from dotenv import load_dotenv
load_dotenv()

import os
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("server")

# JWT Configuration
JWT_ALGORITHM = "HS256"

def get_jwt_secret() -> str:
    return os.environ["JWT_SECRET"]

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")

# Auth cookies are Secure (HTTPS-only) whenever the site is served over HTTPS.
# COOKIE_SECURE=true/false overrides; default follows FRONTEND_URL so local http dev keeps working.
_cookie_secure_env = os.environ.get("COOKIE_SECURE", "").strip().lower()
COOKIE_SECURE = (_cookie_secure_env in ("1", "true", "yes")) if _cookie_secure_env else FRONTEND_URL.startswith("https://")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@bidca.ca")
SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL", "support@bidca.ca")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

# Local upload storage (default: backend/uploads, same as the original server.py location)
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", str(Path(__file__).resolve().parent.parent / "uploads")))

# Sign-in lockout: this many hours after 5 consecutive failed attempts (client spec section 3)
LOGIN_LOCKOUT_HOURS = float(os.environ.get("LOGIN_LOCKOUT_HOURS", "12"))
