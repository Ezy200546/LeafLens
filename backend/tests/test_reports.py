import pytest

from leaflens import accounts, classifier, config, plots, reports
from leaflens.common import ServiceError


def err(fn, *a, **k):
    with pytest.raises(ServiceError) as e:
        fn(*a, **k)
    return e.value


# ---------------------------------------------------------------- no fake detection
def test_no_model_means_no_diagnosis_and_nothing_saved(con, make):
    f = make.farmer()
    e = err(reports.create_report, con, f, make.img("blast"))
    assert e.status == 503 and e.code == "model_unavailable" and e.extra["missing"]
    assert con.execute("SELECT COUNT(*) AS n FROM reports").fetchone()["n"] == 0
    assert classifier.status()["available"] is False


# ---------------------------------------------------------------- detection with a test double
def test_confident_result_has_treatment_and_no_consultation(con, make, stub_model):
    f = make.farmer()
    r = reports.create_report(con, f, make.img("blast"))
    assert r["status"] == "ai_result" and r["ai"]["disease_key"] == "blast"
    assert r["ai"]["confidence"] == 0.93 and r["treatment"]["treatment"] and r["review"] is None
    assert [h["id"] for h in reports.list_reports(con, f)] == [r["id"]]


def test_low_confidence_goes_to_nearest_agronomist(con, make, stub_model):
    near = make.agronomist("near@t.com", district="Mymensingh")
    make.agronomist("far@t.com", district="Khulna")
    f = make.farmer(district="Mymensingh")
    stub_model.result = ("brown_spot", 0.40)
    r = reports.create_report(con, f, make.img("unclear"))
    assert r["status"] == "awaiting_agronomist" and r["review"]["reason"] == "low_confidence"
    assert r["review"]["agronomist"]["id"] == near["id"]


def test_pending_agronomist_never_receives_cases(con, make, stub_model):
    make.agronomist("pending@t.com", district="Mymensingh", approve=False)
    f = make.farmer(district="Mymensingh")
    stub_model.result = ("brown_spot", 0.40)
    r = reports.create_report(con, f, make.img("unclear"))
    assert r["review"]["agronomist"] is None            # waits in the shared queue instead


def test_bad_photo_is_rejected_before_the_model(con, make, stub_model):
    f = make.farmer()
    for kind in ("blurry", "dark"):
        e = err(reports.create_report, con, f, make.img(kind))
        assert e.status == 422 and e.code == "bad_image" and e.extra["issues"]
    assert err(reports.create_report, con, f, b"not an image").status == 422
    assert con.execute("SELECT COUNT(*) AS n FROM reports").fetchone()["n"] == 0


def test_report_attached_to_own_plot_only(con, make, stub_model):
    a, b = make.farmer(), make.farmer()
    p = plots.create(con, a, {"name": "P1", "area_hectares": 1})
    r = reports.create_report(con, a, make.img(), plot_id=p["id"])
    assert r["plot"]["id"] == p["id"]
    assert len(reports.list_reports(con, a, plot_id=p["id"])) == 1
    assert err(reports.create_report, con, b, make.img(), plot_id=p["id"]).status == 404


# ---------------------------------------------------------------- privacy
def test_reports_are_private(con, make, stub_model):
    a, b = make.farmer(), make.farmer()
    ag = make.agronomist()
    r = reports.create_report(con, a, make.img())
    assert err(reports.get_report, con, b, r["id"]).status == 404
    assert err(reports.image_path, con, b, r["id"]).status == 404
    assert err(reports.get_report, con, ag, r["id"]).status == 404     # agronomists see only consultations
    assert reports.image_path(con, a, r["id"]).is_file()
    assert reports.list_reports(con, b) == []


# ---------------------------------------------------------------- consultation workflow
def test_farmer_disagrees_chosen_agronomist_answers(con, make, stub_model):
    near = make.agronomist("n@t.com", district="Mymensingh")
    chosen = make.agronomist("c@t.com", district="Khulna")
    f = make.farmer(district="Mymensingh")
    r = reports.create_report(con, f, make.img())
    r = reports.consult(con, f, r["id"], note="Leaves look different to me", agronomist_id=chosen["id"], disagree=True)
    assert r["review"]["reason"] == "farmer_disagreed" and r["review"]["agronomist"]["id"] == chosen["id"]
    assert err(reports.consult, con, f, r["id"], note="again").status == 409      # one open consultation
    assert reports.queue(con, near) == []                                          # not the nearest one
    items = reports.queue(con, chosen)
    assert items[0]["report_id"] == r["id"] and items[0]["farmer"]["name"]
    assert "email" not in items[0]["farmer"] and "phone" not in items[0]["farmer"]
    reports.accept(con, chosen, r["id"])
    assert reports.get_report(con, f, r["id"])["status"] == "in_review"
    done = reports.reply(con, chosen, r["id"], "brown_spot", "Apply the recommended fungicide and drain the field.")
    assert done["status"] == "agronomist_answered"
    assert done["final"]["disease_key"] == "brown_spot" and done["final"]["source"] == "agronomist"
    assert done["treatment"]["disease_key"] == "brown_spot"                       # treatment follows the answer
    assert done["ai"]["disease_key"] == "blast"                                   # the AI result is kept
    assert [e["kind"] for e in done["events"]][-1] == "agronomist_reply"


def test_consult_unavailable_agronomist_and_other_farmers_report(con, make, stub_model):
    pend = make.agronomist("pp@t.com", approve=False)
    a, b = make.farmer(), make.farmer()
    r = reports.create_report(con, a, make.img())
    assert err(reports.consult, con, a, r["id"], agronomist_id=pend["id"]).status == 404
    assert err(reports.consult, con, b, r["id"]).status == 404


def test_decline_moves_to_next_nearest(con, make, stub_model):
    first = make.agronomist("d1@t.com", district="Mymensingh")
    second = make.agronomist("d2@t.com", district="Dhaka")
    f = make.farmer(district="Mymensingh")
    stub_model.result = ("blast", 0.3)
    r = reports.create_report(con, f, make.img())
    assert r["review"]["agronomist"]["id"] == first["id"]
    reports.decline(con, first, r["id"])
    assert reports.get_report(con, f, r["id"])["review"]["agronomist"]["id"] == second["id"]
    assert err(reports.reply, con, first, r["id"], "blast", "I should not be able to answer this").status == 409


def test_timeout_reassigns(con, make, stub_model, monkeypatch):
    first = make.agronomist("t1@t.com", district="Mymensingh")
    second = make.agronomist("t2@t.com", district="Dhaka")
    f = make.farmer(district="Mymensingh")
    stub_model.result = ("blast", 0.3)
    r = reports.create_report(con, f, make.img())
    con.execute("UPDATE reviews SET assigned_at = now() - interval '2 days'")
    con.commit()
    assert reports.get_report(con, f, r["id"])["review"]["agronomist"]["id"] == second["id"]


def test_suspension_moves_open_cases(con, make, stub_model):
    admin = make.admin()
    first = make.agronomist("s1@t.com", district="Mymensingh")
    second = make.agronomist("s2@t.com", district="Dhaka")
    f = make.farmer(district="Mymensingh")
    stub_model.result = ("blast", 0.3)
    r = reports.create_report(con, f, make.img())
    accounts.suspend(con, admin, first["id"], "Complaint received")
    assert reports.get_report(con, f, r["id"])["review"]["agronomist"]["id"] == second["id"]
    assert err(reports.queue, con, first).code == "agronomist_suspended"


def test_shared_queue_is_picked_up_when_someone_is_approved(con, make, stub_model):
    admin = make.admin()
    f = make.farmer(district="Dhaka")
    stub_model.result = ("blast", 0.3)
    r = reports.create_report(con, f, make.img())
    assert r["review"]["agronomist"] is None
    ag = make.agronomist("late@t.com", district="Dhaka", approve=False)
    accounts.approve(con, admin, ag["id"])
    assert reports.get_report(con, f, r["id"])["review"]["agronomist"]["id"] == ag["id"]


def test_reply_validation_and_roles(con, make, stub_model):
    ag = make.agronomist()
    f = make.farmer(district="Dhaka")
    stub_model.result = ("blast", 0.3)
    r = reports.create_report(con, f, make.img())
    assert err(reports.reply, con, ag, r["id"], "made_up_disease", "Some long enough advice here").status == 400
    assert err(reports.reply, con, ag, r["id"], "blast", "short").status == 400
    assert err(reports.reply, con, f, r["id"], "blast", "Farmers cannot reply to consultations").status == 403
    assert err(reports.queue, con, f).status == 403


def test_dashboards(con, make, stub_model):
    f, ag = make.farmer(district="Dhaka"), make.agronomist(district="Dhaka")
    stub_model.result = ("blast", 0.3)
    reports.create_report(con, f, make.img())
    d = reports.dashboard(con, f)
    assert d["reports"] == 1 and d["open_consultations"] == 1 and d["model"]["available"]
    assert reports.dashboard(con, ag)["open"] == 1


def test_treatments_are_marked_as_draft(con):
    t = reports.get_treatment(con, "blast")
    assert t["reviewed"] is False and t["treatment"]
    assert err(reports.get_treatment, con, "nope").status == 404
