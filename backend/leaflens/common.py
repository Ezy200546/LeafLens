"""Shared helpers for the service modules."""
import re

from . import config


class ServiceError(Exception):
    """An expected problem (bad input, no permission...). The API turns it into a JSON error."""

    def __init__(self, message, status=400, code=None, extra=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.extra = extra or {}


def ts(v):
    """datetime -> epoch seconds (what the mobile app expects)."""
    return v.timestamp() if v else None


def iso_date(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


def fresh_user(con, user_id):
    return con.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()


def check_usable(u):
    """Raise if this account may not use the system right now. Runs on EVERY request."""
    if u["role"] == "agronomist":
        if u["status"] == "pending":
            raise ServiceError("Your agronomist application is awaiting administrator verification. "
                               "You can log in once it has been approved.", 403, "agronomist_pending")
        if u["status"] == "rejected":
            raise ServiceError("Your agronomist application was not approved.", 403, "agronomist_rejected")
        if u["status"] == "suspended":
            raise ServiceError("Your agronomist account is suspended. Please contact the administrator.",
                               403, "agronomist_suspended")
    if u["status"] not in ("active", "approved"):
        raise ServiceError("This account is disabled.", 403, "account_disabled")


def actor(con, user, role):
    """Re-read the acting user from the database and make sure they may act in this role.

    Defence in depth: the web layer checks, and every service checks again, so a suspended
    agronomist is stopped even if a stale user object is passed in.
    """
    u = fresh_user(con, user["id"]) if user else None
    if not u:
        raise ServiceError("Please log in.", 401)
    check_usable(u)
    if u["role"] != role:
        names = {"farmer": "farmers", "agronomist": "verified agronomists", "admin": "administrators"}
        raise ServiceError(f"This action is only for {names[role]}.", 403)
    return u


# ---- text validation ----
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?\d{7,15}$")


def clean_text(value, label, min_len=1, max_len=200, required=True):
    v = value.strip() if isinstance(value, str) else ("" if value is None else str(value).strip())
    if not v:
        if required:
            raise ServiceError(f"{label} is required.")
        return None
    if len(v) < min_len:
        raise ServiceError(f"{label} must be at least {min_len} characters.")
    if len(v) > max_len:
        raise ServiceError(f"{label} must be at most {max_len} characters.")
    return v


def clean_email(value):
    v = clean_text(value, "Email address", max_len=254).lower()
    if not EMAIL_RE.match(v):
        raise ServiceError("Please enter a valid email address.")
    return v


MIN_PASSWORD = 8


def clean_password(value):
    if not isinstance(value, str) or len(value) < MIN_PASSWORD:
        raise ServiceError(f"Password must be at least {MIN_PASSWORD} characters.")
    if len(value) > 200:
        raise ServiceError("Password is too long.")
    return value


def clean_phone(value):
    v = re.sub(r"[\s\-()]", "", clean_text(value, "Phone number", max_len=30))
    if not PHONE_RE.match(v):
        raise ServiceError("Please enter a valid phone number (7 to 15 digits, optional + at the start).")
    return v
