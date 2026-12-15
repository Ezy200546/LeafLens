"""Test set-up. Tests NEVER touch your real database:

* they need TEST_DATABASE_URL, whose database name must end in "_test" and differ from DATABASE_URL
* every test runs inside its own throw-away schema that is dropped afterwards
"""
import os
import re
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from leaflens import classifier, config, db  # noqa: E402
import synth  # noqa: E402

TEST_URL = os.getenv("TEST_DATABASE_URL")


def _dbname(url):
    return re.sub(r"[?].*$", "", url).rstrip("/").rsplit("/", 1)[-1]


@pytest.fixture(scope="session", autouse=True)
def _guard():
    if not TEST_URL:
        pytest.exit("Set TEST_DATABASE_URL to a throw-away database whose name ends in _test.", returncode=2)
    if not _dbname(TEST_URL).endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must point at a database whose name ends in _test.", returncode=2)
    if os.getenv("DATABASE_URL") and _dbname(os.getenv("DATABASE_URL")) == _dbname(TEST_URL):
        pytest.exit("TEST_DATABASE_URL must not be the same database as DATABASE_URL.", returncode=2)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    schema = "t_" + uuid.uuid4().hex[:12]
    monkeypatch.setattr(config, "DATABASE_URL", TEST_URL)
    monkeypatch.setattr(config, "DB_SEARCH_PATH", None)
    admin = db.connect()
    admin.execute(f"CREATE SCHEMA {schema}")
    admin.commit()
    admin.close()
    monkeypatch.setattr(config, "DB_SEARCH_PATH", schema)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(config, "DOCUMENT_DIR", tmp_path / "documents")
    (tmp_path / "documents").mkdir()
    classifier.reset()
    c = db.connect()
    db.init(c)
    c.close()
    yield schema
    monkeypatch.setattr(config, "DB_SEARCH_PATH", None)
    c = db.connect()
    c.execute(f"DROP SCHEMA {schema} CASCADE")
    c.commit()
    c.close()


@pytest.fixture
def con(isolated):
    c = db.connect()
    yield c
    c.close()


@pytest.fixture
def stub_model(monkeypatch):
    """TEST DOUBLE ONLY: pretends a trained model exists so the workflow can be tested.
    `stub_model.result = ("blast", 0.93)` chooses what it 'predicts'. The real app never does this."""
    class Stub:
        result = ("blast", 0.93)
    s = Stub()
    monkeypatch.setattr(classifier, "status", lambda: {"available": True, "backend": "stub", "model_version": "stub-1",
                                                       "classes": [], "missing": []})

    def predict(img):
        top, conf = s.result
        rest = (1 - conf) / 3
        probs = {k: rest for k in ("healthy", "blast", "brown_spot", "bacterial_blight")}
        probs[top] = conf
        return {"probs": probs, "top": top, "confidence": conf, "model_version": "stub-1"}
    monkeypatch.setattr(classifier, "predict", predict)
    return s


PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


@pytest.fixture
def make(con):
    """Helpers that create accounts through the real service functions."""
    from leaflens import accounts

    class M:
        n = 0

        def farmer(self, email=None, district="Mymensingh"):
            M.n += 1
            _, u = accounts.register_farmer(con, "Test Farmer", email or f"f{M.n}@t.com", "password123",
                                            "01710000000", district)
            return u

        def agronomist(self, email=None, district="Dhaka", approve=True):
            M.n += 1
            email = email or f"a{M.n}@t.com"
            accounts.apply_as_agronomist(con, "Test Agronomist", email, "password123", "01710000001", district,
                                         "BSc Agriculture", "BAU", 5, "Rice specialist with field experience.",
                                         PDF, "cert.pdf")
            row = con.execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
            if approve:
                accounts.approve(con, self.admin(), row["id"])
                row = con.execute("SELECT * FROM users WHERE id = %s", (row["id"],)).fetchone()
            return row

        def admin(self):
            r = con.execute("SELECT * FROM users WHERE role = 'admin'").fetchone()
            if r:
                return r
            db.create_admin(con, "Admin", "root@t.com", "a-long-secret-1")
            return con.execute("SELECT * FROM users WHERE role = 'admin'").fetchone()

        def img(self, kind="blast"):
            return synth.jpeg(getattr(synth, kind)())
    return M()
