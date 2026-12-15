"""Accounts: login, farmer registration, agronomist application, administrator review.

Account statuses (users.status)
  farmer / admin : active | disabled
  agronomist     : pending (waiting for review) | approved | rejected | suspended
Only an APPROVED agronomist may use agronomist features. Farmer details are self-declared and the
phone number is not verified (no OTP in this prototype). Agronomists are verified by a manual
administrator review of the qualification document they upload.
"""
import re
import time
import uuid

import jwt

from . import config, db, districts
from .common import (ServiceError, actor, check_usable, clean_email, clean_password, clean_phone,
                     clean_text, fresh_user, ts)


# =============================================================================== tokens
def make_token(user_id: int) -> str:
    now = int(time.time())
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + config.TOKEN_DAYS * 86400},
                      config.SECRET, algorithm="HS256")


def authenticate(con, token):
    """Return the user row for a valid token, or raise ServiceError (401 / 403)."""
    try:
        uid = int(jwt.decode(token or "", config.SECRET, algorithms=["HS256"])["sub"])
    except Exception:
        raise ServiceError("Please log in.", 401)
    u = fresh_user(con, uid)
    if not u:
        raise ServiceError("Please log in.", 401)
    check_usable(u)
    return u


def public_user(u):
    return {k: u[k] for k in ("id", "name", "role", "email", "phone", "district", "village", "status", "lat", "lon")}


def login(con, email, password):
    u = con.execute("SELECT * FROM users WHERE email = %s", ((email or "").lower().strip(),)).fetchone()
    # Password first: account status is not revealed to someone who does not know the password.
    if not u or not db.check_pw(password or "", u["pw_hash"]):
        raise ServiceError("Wrong email or password.", 401)
    check_usable(u)
    return make_token(u["id"]), public_user(u)


# =============================================================================== registration
def _district(value):
    found = districts.lookup(value if isinstance(value, str) else "")
    if not found:
        raise ServiceError("Please choose your district from the list.")
    return found


def _email_free(con, email):
    if con.execute("SELECT 1 AS x FROM users WHERE email = %s", (email,)).fetchone():
        raise ServiceError("That email is already registered.", 409)


def register_farmer(con, name, email, password, phone, district, village=None, farmer_id_number=None):
    """Self-registration. The role is ALWAYS 'farmer': there is deliberately no role parameter."""
    name = clean_text(name, "Full name", min_len=2, max_len=100)
    email = clean_email(email)
    clean_password(password)
    phone = clean_phone(phone)
    district, lat, lon = _district(district)
    village = clean_text(village, "Village", max_len=100, required=False)
    farmer_id_number = clean_text(farmer_id_number, "Farmer ID", max_len=50, required=False)
    _email_free(con, email)
    try:
        uid = db.add_user(con, name, "farmer", email, password, status="active", district=district, phone=phone,
                          village=village, farmer_id_number=farmer_id_number, lat=lat, lon=lon)
    except db.DuplicateEmail:
        raise ServiceError("That email is already registered.", 409)
    con.commit()
    return make_token(uid), public_user(fresh_user(con, uid))


_DOC_TYPES = [(b"%PDF-", "application/pdf", "pdf"),
              (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
              (b"\xff\xd8\xff", "image/jpeg", "jpg")]


def sniff_document(data: bytes):
    """Return (mime, extension) from the file's real bytes, not its name. None if not allowed."""
    for magic, mime, ext in _DOC_TYPES:
        if data.startswith(magic):
            return mime, ext
    return None


def apply_as_agronomist(con, name, email, password, phone, district, qualification, institution,
                        experience_years, bio, document: bytes, document_filename: str):
    """Create an agronomist account in status 'pending'. NO session is issued."""
    name = clean_text(name, "Full name", min_len=2, max_len=100)
    email = clean_email(email)
    clean_password(password)
    phone = clean_phone(phone)
    district, lat, lon = _district(district)
    qualification = clean_text(qualification, "Agricultural qualification", min_len=2, max_len=200)
    institution = clean_text(institution, "Institution / university", min_len=2, max_len=200)
    try:
        years = int(str(experience_years).strip())
    except (TypeError, ValueError):
        raise ServiceError("Years of experience must be a whole number.")
    if not 0 <= years <= 70:
        raise ServiceError("Years of experience must be between 0 and 70.")
    bio = clean_text(bio, "Professional description", min_len=20, max_len=1000)

    if not document:
        raise ServiceError("Please upload a supporting qualification document (PDF or image).")
    if len(document) > config.MAX_DOCUMENT_BYTES:
        raise ServiceError(f"The document is larger than {config.MAX_DOCUMENT_BYTES // (1024 * 1024)} MB.")
    kind = sniff_document(document)
    if not kind:
        raise ServiceError("The document must be a PDF, PNG or JPEG file.")
    mime, ext = kind
    _email_free(con, email)

    config.DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}.{ext}"            # random name, in a folder that is NOT web-served
    path = config.DOCUMENT_DIR / stored
    path.write_bytes(document)
    shown = re.sub(r"[^A-Za-z0-9._ -]", "_", (document_filename or "document").split("/")[-1].split("\\")[-1])[:100]
    try:
        uid = db.add_user(con, name, "agronomist", email, password, status="pending", district=district,
                          phone=phone, lat=lat, lon=lon)
        db.add_profile(con, uid, qualification, institution, years, bio, stored, shown, mime)
        con.commit()
    except db.DuplicateEmail:
        path.unlink(missing_ok=True)
        raise ServiceError("That email is already registered.", 409)
    except Exception:
        con.rollback()
        path.unlink(missing_ok=True)
        raise
    return {"status": "pending",
            "message": "Application received. An administrator will review your qualifications and document. "
                       "You can log in after your application is approved."}


# =============================================================================== administrator
_SELECT = """
SELECT p.user_id AS id, u.name, u.email, u.phone, u.district, u.lat, u.lon, u.status,
       p.qualification, p.institution, p.experience_years, p.bio,
       p.document_path IS NOT NULL AS has_document, p.document_name, p.document_type,
       p.submitted_at, p.reviewed_at, rv.name AS reviewed_by_name, p.rejection_reason,
       p.suspended_at, sp.name AS suspended_by_name, p.suspension_reason
FROM agronomist_profiles p
JOIN users u ON u.id = p.user_id
LEFT JOIN users rv ON rv.id = p.reviewed_by
LEFT JOIN users sp ON sp.id = p.suspended_by
"""


def _shape(r):
    out = dict(r)
    for k in ("submitted_at", "reviewed_at", "suspended_at"):
        out[k] = ts(out[k])
    return out


def list_applications(con, user, status=None):
    actor(con, user, "admin")
    if status:
        if status not in ("pending", "approved", "rejected", "suspended"):
            raise ServiceError("Unknown status.")
        rows = con.execute(_SELECT + " WHERE u.status = %s ORDER BY p.submitted_at", (status,))
    else:
        rows = con.execute(_SELECT + " ORDER BY p.submitted_at")
    return [_shape(r) for r in rows]


def get_application(con, user, agronomist_id):
    actor(con, user, "admin")
    r = con.execute(_SELECT + " WHERE p.user_id = %s", (agronomist_id,)).fetchone()
    if not r:
        raise ServiceError("Application not found.", 404)
    return _shape(r)


def _move_status(con, agronomist_id, allowed_from, new_status):
    """Atomic status change: only succeeds if the agronomist is currently in an allowed state."""
    cur = con.execute("UPDATE users SET status = %s WHERE id = %s AND role = 'agronomist' AND status = ANY(%s)",
                      (new_status, agronomist_id, list(allowed_from)))
    if cur.rowcount != 1:
        row = con.execute("SELECT status FROM users WHERE id = %s AND role = 'agronomist'", (agronomist_id,)).fetchone()
        if not row:
            raise ServiceError("Agronomist not found.", 404)
        raise ServiceError(f"This agronomist is {row['status']}; that action is not possible now.", 409)


def approve(con, user, agronomist_id):
    admin = actor(con, user, "admin")
    _move_status(con, agronomist_id, ("pending", "rejected"), "approved")
    con.execute("UPDATE agronomist_profiles SET reviewed_at = now(), reviewed_by = %s, rejection_reason = NULL "
                "WHERE user_id = %s", (admin["id"], agronomist_id))
    con.commit()
    return get_application(con, admin, agronomist_id)


def reject(con, user, agronomist_id, reason):
    admin = actor(con, user, "admin")
    reason = clean_text(reason, "Rejection reason", min_len=3, max_len=1000)
    _move_status(con, agronomist_id, ("pending",), "rejected")
    con.execute("UPDATE agronomist_profiles SET reviewed_at = now(), reviewed_by = %s, rejection_reason = %s "
                "WHERE user_id = %s", (admin["id"], reason, agronomist_id))
    con.commit()
    return get_application(con, admin, agronomist_id)


def suspend(con, user, agronomist_id, reason):
    from . import reports      # local import: reports needs accounts' helpers, not the other way round
    admin = actor(con, user, "admin")
    reason = clean_text(reason, "Suspension reason", min_len=3, max_len=1000)
    _move_status(con, agronomist_id, ("approved",), "suspended")
    con.execute("UPDATE agronomist_profiles SET suspended_at = now(), suspended_by = %s, suspension_reason = %s "
                "WHERE user_id = %s", (admin["id"], reason, agronomist_id))
    reports.release_reviews(con, agronomist_id)   # open consultations move to the next nearest agronomist
    con.commit()
    return get_application(con, admin, agronomist_id)


def reactivate(con, user, agronomist_id):
    admin = actor(con, user, "admin")
    _move_status(con, agronomist_id, ("suspended",), "approved")
    con.commit()
    return get_application(con, admin, agronomist_id)


# ---- qualification document: opened through a short-lived link so the phone can show it ----
def document_link(con, user, agronomist_id):
    admin = actor(con, user, "admin")
    r = con.execute("SELECT document_path FROM agronomist_profiles WHERE user_id = %s", (agronomist_id,)).fetchone()
    if not r or not r["document_path"]:
        raise ServiceError("No document on file.", 404)
    token = jwt.encode({"doc": agronomist_id, "by": admin["id"], "exp": int(time.time()) + 600},
                       config.SECRET, algorithm="HS256")
    return {"path": f"/documents/{token}", "expires_in": 600}


def document_by_token(con, token):
    """Return (path, name, mime). The token is only issued to administrators and expires in 10 minutes."""
    try:
        agronomist_id = int(jwt.decode(token, config.SECRET, algorithms=["HS256"])["doc"])
    except Exception:
        raise ServiceError("This link is invalid or has expired.", 403)
    r = con.execute("SELECT document_path, document_name, document_type FROM agronomist_profiles "
                    "WHERE user_id = %s", (agronomist_id,)).fetchone()
    if not r or not r["document_path"]:
        raise ServiceError("No document on file.", 404)
    path = (config.DOCUMENT_DIR / r["document_path"]).resolve()
    if config.DOCUMENT_DIR.resolve() not in path.parents or not path.is_file():
        raise ServiceError("Document file is missing.", 404)
    return path, r["document_name"] or path.name, r["document_type"]


# =============================================================================== farmer-facing directory
def verified_agronomists(con, user):
    """Approved agronomists, nearest first, for a farmer to choose from. No contact details are shared."""
    farmer = actor(con, user, "farmer")
    from .reports import haversine_km
    rows = con.execute(_SELECT + " WHERE u.status = 'approved'").fetchall()
    out = []
    for r in rows:
        km = haversine_km(farmer["lat"], farmer["lon"], r["lat"], r["lon"]) \
            if None not in (farmer["lat"], farmer["lon"], r["lat"], r["lon"]) else None
        out.append({"id": r["id"], "name": r["name"], "district": r["district"],
                    "qualification": r["qualification"], "institution": r["institution"],
                    "experience_years": r["experience_years"], "bio": r["bio"],
                    "distance_km": round(km) if km is not None else None,
                    "is_demo": r["qualification"].startswith("Demo account")})
    out.sort(key=lambda a: (a["distance_km"] is None, a["distance_km"] or 0, a["name"]))
    return out
