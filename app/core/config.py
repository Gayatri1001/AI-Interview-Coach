import os
from dotenv import load_dotenv

load_dotenv()

# Existing configuration
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

# JWT authentication configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip()
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256").strip()
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

# Validate required settings
if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL is missing. Set it in your .env file."
    )

if not GEMINI_API_KEY:
    raise ValueError(
        "GEMINI_API_KEY is missing. Set it in your .env file."
    )

if not JWT_SECRET_KEY:
    raise ValueError(
        "JWT_SECRET_KEY is missing. Set it in your .env file."
    )

if len(JWT_SECRET_KEY) < 32:
    raise ValueError(
        "JWT_SECRET_KEY must be at least 32 characters long."
    )

if JWT_ALGORITHM != "HS256":
    raise ValueError(
        "JWT_ALGORITHM must be HS256 for this configuration."
    )

if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError(
        "ACCESS_TOKEN_EXPIRE_MINUTES must be positive."
    )