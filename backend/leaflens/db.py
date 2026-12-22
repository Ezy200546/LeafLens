"""PostgreSQL access (psycopg 3). Simple on purpose: one short-lived connection per request, plain SQL.

The schema lives in ../database/*.sql (numbered files, safe to run repeatedly). `init()` runs them.
"""
import hashlib
import hmac
import json
import os
import re

import psycopg
from psycopg import errors
from psycopg.rows import dict_row

from . import config, districts, knowledge


class DuplicateEmail(Exception):
    pass


def connect():
    if not config.DATABASE_URL:
        found = "exists but has no usable DATABASE_URL line (save it as UTF-8 and use DATABASE_URL=...)" \
            if config.ENV_FILE.exists() else "does not exist"
        raise RuntimeError(f"DATABASE_URL is not set. The settings file {config.ENV_FILE} {found}. "
                           "Copy backend/.env.example to backend/.env, then start the backend again (see README).")
    kwargs = {"row_factory": dict_row, "connect_timeout": 10}   # fail fast instead of hanging if PostgreSQL is down
    if config.DB_SEARCH_PATH:
        if not re.fullmatch(r"[a-z0-9_]+", config.DB_SEARCH_PATH):
            raise RuntimeError("Invalid schema name for tests")
        kwargs["options"] = f"-c search_path={config.DB_SEARCH_PATH}"
    return psycopg.connect(config.DATABASE_URL, **kwargs)


def init(con):
    """Create / upgrade the tables by running database/*.sql in order, then add the treatment texts.

    Never drops anything and is safe to run on every start-up.
    """
    files = sorted(config.SQL_DIR.glob("[0-9][0-9]_*.sql"))
    if not files:
        raise RuntimeError(f"No SQL files found in {config.SQL_DIR}")
    con.execute("SELECT 1 AS ok FROM (SELECT pg_advisory_xact_lock(727274)) AS x")   # one migrator at a time
    for f in files:
        con.execute(f.read_text(encoding="utf-8"))
    seed_treatments(con)
    con.commit()


def seed_treatments(con):
    """Insert the draft treatment guidance for any disease that has no row yet (never overwrites)."""
    for key, d in knowledge.DISEASES.items():
        con.execute(
            """INSERT INTO treatments(disease_key, name, symptoms, treatment, prevention)
               VALUES (%s,%s,%s,%s::jsonb,%s::jsonb) ON CONFLICT (disease_key) DO NOTHING""",
            (key, d["name"], d["symptoms"], json.dumps(d["treatment"]), json.dumps(d["prevention"])))


# ---------------- passwords (PBKDF2, same scheme as the earlier prototype so old hashes still work) ----
def hash_pw(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    dig = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return salt.hex() + "$" + dig.hex()


def check_pw(password: str, stored: str) -> bool:
    try:
        salt_hex, dig_hex = stored.split("$")
        again = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 100_000)
    except ValueError:
        return False
    return hmac.compare_digest(again.hex(), dig_hex)


# ---------------- users ----------------
def add_user(con, name, role, email, password, *, status, district=None, phone=None, village=None,
             farmer_id_number=None, lat=None, lon=None) -> int:
    """Insert a user and return its id. Raises DuplicateEmail if the e-mail is already used."""
    try:
        row = con.execute(
            """INSERT INTO users(name, role, email, pw_hash, status, district, phone, village,
                                 farmer_id_number, lat, lon)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (name, role, email.lower().strip(), hash_pw(password), status, district, phone, village,
             farmer_id_number, lat, lon)).fetchone()
    except errors.UniqueViolation:
        con.rollback()
        raise DuplicateEmail(email)
    return row["id"]


def add_profile(con, user_id, qualification, institution, experience_years, bio,
                document_path=None, document_name=None, document_type=None):
    con.execute(
        """INSERT INTO agronomist_profiles(user_id, qualification, institution, experience_years, bio,
                                           document_path, document_name, document_type)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (user_id, qualification, institution, experience_years, bio, document_path, document_name, document_type))


def event(con, report_id, kind, text):
    con.execute("INSERT INTO report_events(report_id, kind, text) VALUES (%s,%s,%s)", (report_id, kind, text))


# ---------------- administrator ----------------
MIN_ADMIN_PASSWORD = 10


def create_admin(con, name, email, password) -> int:
    if len(password) < MIN_ADMIN_PASSWORD:
        raise ValueError(f"Administrator password must be at least {MIN_ADMIN_PASSWORD} characters.")
    if password.lower() in {"admin", "password", "administrator"} or password == DEMO_PASSWORD:
        raise ValueError("That administrator password is too easy to guess.")
    uid = add_user(con, name, "admin", email, password, status="active")
    con.commit()
    return uid


def ensure_admin(con) -> str:
    """Create the administrator from LEAFLENS_ADMIN_EMAIL / LEAFLENS_ADMIN_PASSWORD, if both are set.

    Never overwrites an existing account and never invents a password.
    """
    email, password = config.ADMIN_EMAIL, config.ADMIN_PASSWORD
    if not email or not password:
        return "not configured"
    if con.execute("SELECT 1 AS x FROM users WHERE email = %s", (email.lower().strip(),)).fetchone():
        return "already exists"
    create_admin(con, "Administrator", email, password)
    return "created"


# ---------------- optional demo accounts (scripts/seed_demo.py) ----------------
DEMO_PASSWORD = "demo12345"   # demo accounts only. Rejected as an administrator password.
DEMO_FARMERS = [("Rahim Uddin", "rahim@demo.com", "Mymensingh", "01710000001"),
                ("Karim Mia", "karim@demo.com", "Rajshahi", "01710000002")]
DEMO_AGRONOMISTS = [("Demo Agronomist (Dhaka)", "anwar@demo.com", "Dhaka"),
                    ("Demo Agronomist (Rajshahi)", "salma@demo.com", "Rajshahi"),
                    ("Demo Agronomist (Mymensingh)", "hasan@demo.com", "Mymensingh"),
                    ("Demo Agronomist (Khulna)", "nusrat@demo.com", "Khulna")]
DEMO_NOTE = ("DEMO ACCOUNT for demonstrations. This agronomist was NOT verified from real documents.")


def seed_demo(con) -> bool:
    """Create demo accounts if the database has no users yet. Returns True if it did."""
    if con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]:
        return False
    for name, email, district, phone in DEMO_FARMERS:
        _, lat, lon = districts.lookup(district)
        add_user(con, name, "farmer", email, DEMO_PASSWORD, status="active", district=district,
                 phone=phone, lat=lat, lon=lon)
    for name, email, district in DEMO_AGRONOMISTS:
        _, lat, lon = districts.lookup(district)
        uid = add_user(con, name, "agronomist", email, DEMO_PASSWORD, status="approved",
                       district=district, lat=lat, lon=lon)
        add_profile(con, uid, "Demo account (not verified)", "n/a", 0, DEMO_NOTE)
    con.commit()
    return True
