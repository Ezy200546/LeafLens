import pytest

from leaflens import accounts, db
from leaflens.common import ServiceError
from conftest import PDF


def code(fn, *a, **k):
    with pytest.raises(ServiceError) as e:
        fn(*a, **k)
    return e.value


def test_farmer_registration_and_login(con):
    token, u = accounts.register_farmer(con, "Rahim", "Rahim@Test.com", "password123", "01710000000", "Dhaka")
    assert u["role"] == "farmer" and u["status"] == "active" and token
    assert "pw_hash" not in u
    t2, u2 = accounts.login(con, "rahim@test.com", "password123")
    assert u2["id"] == u["id"]
    assert accounts.authenticate(con, t2)["id"] == u["id"]


def test_duplicate_email_and_validation(con):
    accounts.register_farmer(con, "A B", "a@t.com", "password123", "01710000000", "Dhaka")
    assert code(accounts.register_farmer, con, "A B", "A@t.com", "password123", "01710000000", "Dhaka").status == 409
    for bad in [dict(email="nope"), dict(password="short"), dict(phone="abc"), dict(district="Atlantis"),
                dict(name="")]:
        args = dict(name="Ok Name", email="x@t.com", password="password123", phone="01710000000", district="Dhaka")
        args.update(bad)
        assert code(accounts.register_farmer, con, **args).status == 400


def test_wrong_password(con, make):
    make.farmer("w@t.com")
    assert code(accounts.login, con, "w@t.com", "wrong-password").status == 401
    assert code(accounts.login, con, "nobody@t.com", "password123").status == 401


def test_agronomist_application_is_pending_and_cannot_log_in(con, make):
    make.agronomist("p@t.com", approve=False)
    e = code(accounts.login, con, "p@t.com", "password123")
    assert e.status == 403 and e.code == "agronomist_pending"
    r = con.execute("SELECT * FROM agronomist_profiles").fetchone()
    assert r["document_path"]


def test_application_rejects_bad_documents(con):
    args = ("A Name", "d@t.com", "password123", "01710000001", "Dhaka", "BSc", "BAU", 3,
            "A professional description of my work.")
    assert code(accounts.apply_as_agronomist, con, *args, b"", "x.pdf").status == 400
    assert code(accounts.apply_as_agronomist, con, *args, b"MZ not a pdf", "x.pdf").status == 400
    assert code(accounts.apply_as_agronomist, con, *args, PDF + b"0" * (6 * 1024 * 1024), "x.pdf").status == 400
    assert con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] == 0


def test_admin_approve_reject_suspend_reactivate(con, make):
    admin = make.admin()
    a = make.agronomist("a1@t.com", approve=False)
    accounts.approve(con, admin, a["id"])
    assert accounts.login(con, "a1@t.com", "password123")
    accounts.suspend(con, admin, a["id"], "Complaint received")
    assert code(accounts.login, con, "a1@t.com", "password123").code == "agronomist_suspended"
    accounts.reactivate(con, admin, a["id"])
    assert accounts.login(con, "a1@t.com", "password123")
    b = make.agronomist("b1@t.com", approve=False)
    assert code(accounts.reject, con, admin, b["id"], "").status == 400          # reason required
    accounts.reject(con, admin, b["id"], "Document unreadable")
    assert code(accounts.login, con, "b1@t.com", "password123").code == "agronomist_rejected"
    assert code(accounts.suspend, con, admin, b["id"], "x" * 5).status == 409    # not approved


def test_old_token_stops_working_after_suspension(con, make):
    admin = make.admin()
    a = make.agronomist("s@t.com")
    token, _ = accounts.login(con, "s@t.com", "password123")
    accounts.suspend(con, admin, a["id"], "Under investigation")
    assert code(accounts.authenticate, con, token).code == "agronomist_suspended"


def test_non_admins_cannot_use_admin_functions(con, make):
    f, a = make.farmer(), make.agronomist()
    target = make.agronomist(approve=False)
    for who in (f, a):
        assert code(accounts.approve, con, who, target["id"]).status == 403
        assert code(accounts.list_applications, con, who).status == 403
        assert code(accounts.document_link, con, who, target["id"]).status == 403


def test_document_link_is_signed_and_admin_only(con, make):
    admin = make.admin()
    a = make.agronomist("doc@t.com", approve=False)
    link = accounts.document_link(con, admin, a["id"])
    path, name, mime = accounts.document_by_token(con, link["path"].rsplit("/", 1)[-1])
    assert mime == "application/pdf" and path.read_bytes().startswith(b"%PDF")
    assert code(accounts.document_by_token, con, "garbage").status == 403


def test_verified_directory_only_shows_approved(con, make):
    f = make.farmer(district="Dhaka")
    ok = make.agronomist("ok@t.com", district="Dhaka")
    make.agronomist("pending@t.com", district="Dhaka", approve=False)
    lst = accounts.verified_agronomists(con, f)
    assert [x["id"] for x in lst] == [ok["id"]]
    assert "email" not in lst[0] and "phone" not in lst[0]


def test_admin_password_rules(con):
    for bad in ("short", "administrator", db.DEMO_PASSWORD):
        with pytest.raises(ValueError):
            db.create_admin(con, "A", "adm@t.com", bad)
