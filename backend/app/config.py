from dotenv import load_dotenv
load_dotenv()

import os
import logging
from pathlib import Path
import cloudinary

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("server")

# Cloudinary configuration (MOCK)
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "mock_cloud_name"),
    api_key=os.getenv("CLOUDINARY_API_KEY", "mock_api_key"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET", "mock_api_secret"),
    secure=True
)

# JWT Configuration
JWT_ALGORITHM = "HS256"

def get_jwt_secret() -> str:
    return os.environ["JWT_SECRET"]

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@bidca.ca")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

# Local upload storage (default: backend/uploads, same as the original server.py location)
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", str(Path(__file__).resolve().parent.parent / "uploads")))
