"""Settings. Values come from environment variables or a local `.env` file (never from the code).

Copy `.env.example` to `.env` and fill in your own values.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # the backend/ folder
SQL_DIR = Path(os.getenv("LEAFLENS_SQL_DIR", BASE_DIR.parent / "database"))


ENV_FILE = BASE_DIR / ".env"      # the ONE place backend settings live (copy .env.example to this path)


def _read_env_text(path: Path) -> str:
    """Read a .env file saved by Windows editors too: UTF-8 with or without the invisible BOM marker, or UTF-16."""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def _load_dotenv(path: Path) -> None:
    """Tiny .env reader (KEY=VALUE per line). Real environment variables always win.
    Lines with an empty value (KEY=) are ignored, so a blank line can never override a default."""
    if not path.exists():
        return
    for line in _read_env_text(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()
        if value:
            os.environ.setdefault(key.strip(), value)


_load_dotenv(ENV_FILE)

# ---- database ----
# Example: postgresql://leaflens:YOUR_PASSWORD@localhost:5432/leaflens
DATABASE_URL = os.getenv("DATABASE_URL")
DB_SEARCH_PATH = None        # only the tests set this (they run inside a throw-away schema)

# ---- files ----
DATA_DIR = Path(os.getenv("LEAFLENS_DATA", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"          # leaf photos (served only to their owner / assigned agronomist)
DOCUMENT_DIR = DATA_DIR / "documents"      # agronomist qualification documents (private, admin only)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024

# ---- the MobileNetV2 model ----
MODEL_PATH = Path(os.getenv("LEAFLENS_MODEL", BASE_DIR / "models" / "mobilenetv2_rice.pt"))

# Below this confidence the report is sent to an agronomist automatically.
CONF_THRESHOLD = float(os.getenv("LEAFLENS_THRESHOLD", "0.70"))
# How long an agronomist has to accept a review before it moves to the next nearest one (seconds).
REVIEW_TIMEOUT_S = int(os.getenv("LEAFLENS_TIMEOUT", str(24 * 3600)))

# ---- security ----
DEV_SECRET = "change-me-in-production-please-32-bytes-min"      # development only; set LEAFLENS_SECRET for real use


def clean_secret(value):
    """Blank or missing -> the development default (never an empty signing key). Too short -> refuse to start."""
    value = (value or "").strip()
    if not value:
        return DEV_SECRET
    if len(value) < 16:
        raise RuntimeError("LEAFLENS_SECRET is too short (use at least 16 characters; 32+ is better). "
                           'Generate one with:  python -c "import secrets; print(secrets.token_urlsafe(48))"')
    return value


SECRET = clean_secret(os.getenv("LEAFLENS_SECRET"))
TOKEN_DAYS = int(os.getenv("LEAFLENS_TOKEN_DAYS", "30"))
# Optional first administrator, created at start-up. There is NO default password.
ADMIN_EMAIL = os.getenv("LEAFLENS_ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("LEAFLENS_ADMIN_PASSWORD")

# ---- image quality limits ----
MIN_SIDE_PX = 224
MIN_SHARPNESS = 60.0
MIN_BRIGHT, MAX_BRIGHT = 40, 225
