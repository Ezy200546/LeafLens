"""Reports (diagnosis history), AI detection, treatment lookup and agronomist consultations.

Report status shown to the app
  ai_result            the model answered with enough confidence and nobody has been asked yet
  awaiting_agronomist  a consultation was requested (automatically or by the farmer) and is waiting
  in_review            the agronomist accepted it
  agronomist_answered  the agronomist answered; the answer is shown in the farmer's app

There is NO fake detection: if the trained model is not available, scanning is refused with a clear
message (see classifier.py) and nothing is stored.
"""
import math
import uuid

import cv2
from psycopg import errors

from . import accounts, classifier, config, db, quality
from .common import ServiceError, actor, clean_text, fresh_user, ts
from .knowledge import CLASS_ORDER

REASON_TEXT = {
    "low_confidence": "the model was not sure",
    "farmer_requested": "you asked for a consultation",
    "farmer_disagreed": "you did not agree with the result",
}


# =============================================================================== treatments
def get_treatment(con, key):
    r = con.execute("SELECT * FROM treatments WHERE disease_key = %s", (key,)).fetchone()
    if not r:
        raise ServiceError("Unknown disease.", 404)
    return {"disease_key": r["disease_key"], "name": r["name"], "symptoms": r["symptoms"],
            "treatment": r["treatment"], "prevention": r["prevention"],
            "reviewed": r["reviewed_at"] is not None}      # False = draft guidance, not yet checked by an agronomist


def list_treatments(con):
    keys = [r["disease_key"] for r in con.execute("SELECT disease_key FROM treatments")]
    return [get_treatment(con, k) for k in CLASS_ORDER if k in keys]


def _name(con, key):
    r = con.execute("SELECT name FROM treatments WHERE disease_key = %s", (key,)).fetchone()
    return r["name"] if r else key


# =============================================================================== routing
def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_agronomist(con, lat, lon, exclude=()):
    """Nearest APPROVED agronomist not in `exclude`. Returns (row, km) or (None, None)."""
    rows = con.execute("SELECT * FROM users WHERE role = 'agronomist' AND status = 'approved' "
                       "AND lat IS NOT NULL AND lon IS NOT NULL").fetchall()
    best, best_km = None, None
    for a in rows:
        if a["id"] in exclude:
            continue
        km = haversine_km(lat, lon, a["lat"], a["lon"]) if lat is not None else 0.0
        if best is None or km < best_km:
            best, best_km = a, km
    return best, best_km


def _excluded(con, review_id):
    return {r["agronomist_id"] for r in con.execute(
        "SELECT agronomist_id FROM review_excluded WHERE review_id = %s", (review_id,))}


def _exclude(con, review_id, agronomist_id):
    con.execute("INSERT INTO review_excluded(review_id, agronomist_id) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                (review_id, agronomist_id))


def _assign(con, review_id, preferred_id=None, announce_queue=True):
    """Give a review to the farmer's chosen agronomist, or else to the nearest approved one."""
    rv = con.execute("SELECT * FROM reviews WHERE id = %s", (review_id,)).fetchone()
    report = con.execute("SELECT id, farmer_id FROM reports WHERE id = %s", (rv["report_id"],)).fetchone()
    farmer = fresh_user(con, report["farmer_id"])
    excluded = _excluded(con, review_id)
    agr, km, chosen = None, None, False
    if preferred_id and preferred_id not in excluded:
        agr = con.execute("SELECT * FROM users WHERE id = %s AND role = 'agronomist' AND status = 'approved'",
                          (preferred_id,)).fetchone()
        chosen = agr is not None
    if agr is None:
        agr, km = nearest_agronomist(con, farmer["lat"], farmer["lon"], excluded)
    elif None not in (farmer["lat"], farmer["lon"], agr["lat"], agr["lon"]):
        km = haversine_km(farmer["lat"], farmer["lon"], agr["lat"], agr["lon"])
    if agr is None:
        con.execute("UPDATE reviews SET status = 'awaiting', agronomist_id = NULL, assigned_at = NULL WHERE id = %s",
                    (review_id,))
        if announce_queue:
            db.event(con, report["id"], "queued", "No agronomist is available right now. "
                                                  "Your request is waiting in the shared queue.")
    else:
        con.execute("UPDATE reviews SET status = 'awaiting', agronomist_id = %s, assigned_at = now() WHERE id = %s",
                    (agr["id"], review_id))
        where = f", about {km:.0f} km away" if km is not None else ""
        db.event(con, report["id"], "assigned",
                 f"Sent to {agr['name']} ({agr['district']}){where}" + (" as you chose." if chosen else "."))
    con.commit()


def release_reviews(con, agronomist_id):
    """Move open reviews away from an agronomist (used when they are suspended)."""
    rows = con.execute("SELECT id, report_id FROM reviews WHERE agronomist_id = %s "
                       "AND status IN ('awaiting','in_review') FOR UPDATE", (agronomist_id,)).fetchall()
    for rv in rows:
        _exclude(con, rv["id"], agronomist_id)
        db.event(con, rv["report_id"], "reassigned", "The agronomist is no longer available. "
                                                     "Finding the next nearest one.")
        _assign(con, rv["id"])


def sweep(con):
    """Move stale or unassigned reviews along. Safe to call often (rows are locked while handled)."""
    stale = con.execute(
        """SELECT id, report_id, agronomist_id FROM reviews
           WHERE status = 'awaiting' AND agronomist_id IS NOT NULL
             AND assigned_at < now() - make_interval(secs => %s::float8)
           FOR UPDATE SKIP LOCKED""", (config.REVIEW_TIMEOUT_S,)).fetchall()
    for rv in stale:
        _exclude(con, rv["id"], rv["agronomist_id"])
        db.event(con, rv["report_id"], "timeout", "The agronomist did not respond in time. "
                                                  "Trying the next nearest agronomist.")
        _assign(con, rv["id"])
    waiting = con.execute(
        """SELECT rv.id, f.lat, f.lon FROM reviews rv JOIN reports r ON r.id = rv.report_id
           JOIN users f ON f.id = r.farmer_id
           WHERE rv.status = 'awaiting' AND rv.agronomist_id IS NULL FOR UPDATE OF rv SKIP LOCKED""").fetchall()
    for rv in waiting:
        agr, _ = nearest_agronomist(con, rv["lat"], rv["lon"], _excluded(con, rv["id"]))
        if agr is not None:
            _assign(con, rv["id"])
    con.commit()


# =============================================================================== detection
def model_status():
    return classifier.status()


def create_report(con, user, data: bytes, plot_id=None, notes=None):
    """Analyse a leaf photo with the real model and save the result in the history."""
    farmer = actor(con, user, "farmer")
    plot = None
    if plot_id is not None:
        plot = con.execute("SELECT id, name FROM plots WHERE id = %s AND farmer_id = %s",
                           (plot_id, farmer["id"])).fetchone()
        if not plot:
            raise ServiceError("Plot not found.", 404)
    notes = clean_text(notes, "Notes", max_len=500, required=False)

    st = classifier.status()                                   # refuse BEFORE doing anything else
    if not st["available"]:
        raise ServiceError("The disease detection model is not available yet, so no diagnosis was made.",
                           503, "model_unavailable", {"missing": st["missing"]})
    img = quality.decode(data)
    q = quality.check_quality(img)
    if not q["ok"]:
        raise ServiceError("The photo is not good enough to analyse.", 422, "bad_image", {"issues": q["issues"]})
    try:
        pred = classifier.predict(img)
    except classifier.ModelUnavailable as e:
        raise ServiceError("The disease detection model is not available yet, so no diagnosis was made.",
                           503, "model_unavailable", {"missing": e.missing})

    import json
    name = f"{uuid.uuid4().hex}.jpg"
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(config.UPLOAD_DIR / name), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    row = con.execute(
        """INSERT INTO reports(farmer_id, plot_id, image, predicted, confidence, probs, model_version, quality, notes)
           VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s::jsonb,%s) RETURNING id""",
        (farmer["id"], plot["id"] if plot else None, name, pred["top"], pred["confidence"],
         json.dumps(pred["probs"]), pred["model_version"], json.dumps(q["metrics"]), notes)).fetchone()
    rid = row["id"]
    db.event(con, rid, "scan", f"The model found: {_name(con, pred['top'])} "
                               f"({pred['confidence'] * 100:.0f}% confidence).")
    if pred["confidence"] < config.CONF_THRESHOLD:
        db.event(con, rid, "low_confidence",
                 f"Confidence is below {config.CONF_THRESHOLD * 100:.0f}%, so an agronomist will check this.")
        rv = con.execute("INSERT INTO reviews(report_id, reason) VALUES (%s,'low_confidence') RETURNING id",
                         (rid,)).fetchone()
        _assign(con, rv["id"])
    else:
        con.commit()
    return get_report(con, farmer, rid)


# =============================================================================== reading
_REVIEW_SELECT = """
SELECT rv.*, a.name AS agronomist_name, a.district AS agronomist_district,
       p.qualification, p.institution
FROM reviews rv
LEFT JOIN users a ON a.id = rv.agronomist_id
LEFT JOIN agronomist_profiles p ON p.user_id = rv.agronomist_id
"""


def _review_shape(con, rv):
    if not rv:
        return None
    return {
        "id": rv["id"], "status": rv["status"], "reason": rv["reason"], "farmer_note": rv["farmer_note"],
        "created_at": ts(rv["created_at"]), "assigned_at": ts(rv["assigned_at"]),
        "answered_at": ts(rv["answered_at"]),
        "agronomist": ({"id": rv["agronomist_id"], "name": rv["agronomist_name"],
                        "district": rv["agronomist_district"], "qualification": rv["qualification"],
                        "institution": rv["institution"]} if rv["agronomist_id"] else None),
        "diagnosis": ({"disease_key": rv["diagnosis"], "name": _name(con, rv["diagnosis"])}
                      if rv["diagnosis"] else None),
        "advice": rv["advice"],
    }


def _status_of(rv):
    if rv is None:
        return "ai_result"
    return {"awaiting": "awaiting_agronomist", "in_review": "in_review", "answered": "agronomist_answered"}[rv["status"]]


def _latest_review(con, report_id):
    return con.execute(_REVIEW_SELECT + " WHERE rv.report_id = %s ORDER BY rv.id DESC LIMIT 1",
                       (report_id,)).fetchone()


def _shape(con, r, full):
    rv = _latest_review(con, r["id"])
    plot = con.execute("SELECT id, name FROM plots WHERE id = %s", (r["plot_id"],)).fetchone() if r["plot_id"] else None
    final_key = rv["diagnosis"] if rv and rv["status"] == "answered" else r["predicted"]
    out = {
        "id": r["id"], "created_at": ts(r["created_at"]), "notes": r["notes"],
        "image_url": f"/reports/{r['id']}/image",
        "plot": dict(plot) if plot else None,
        "ai": {"disease_key": r["predicted"], "disease_name": _name(con, r["predicted"]),
               "confidence": r["confidence"], "model_version": r["model_version"]},
        "status": _status_of(rv),
        "final": {"disease_key": final_key, "disease_name": _name(con, final_key),
                  "source": "agronomist" if final_key != r["predicted"] or (rv and rv["status"] == "answered") else "ai"},
        "review": _review_shape(con, rv),
    }
    if full:
        farmer = con.execute("SELECT name, district, village FROM users WHERE id = %s", (r["farmer_id"],)).fetchone()
        out["ai"]["probs"] = r["probs"]
        out["needs_review"] = r["confidence"] < config.CONF_THRESHOLD
        out["farmer"] = dict(farmer)
        out["treatment"] = get_treatment(con, final_key)
        out["events"] = [{"ts": ts(e["ts"]), "kind": e["kind"], "text": e["text"]} for e in con.execute(
            "SELECT ts, kind, text FROM report_events WHERE report_id = %s ORDER BY id", (r["id"],))]
    return out


def _can_view(con, viewer, r):
    if viewer["role"] == "farmer":
        return r["farmer_id"] == viewer["id"]
    rows = con.execute("SELECT agronomist_id, status FROM reviews WHERE report_id = %s", (r["id"],)).fetchall()
    return any(x["agronomist_id"] == viewer["id"] or (x["agronomist_id"] is None and x["status"] == "awaiting")
               for x in rows)


def _report_row(con, report_id):
    r = con.execute("SELECT * FROM reports WHERE id = %s", (report_id,)).fetchone()
    if not r:
        raise ServiceError("Report not found.", 404)
    return r


def _viewer(con, user):
    if user["role"] not in ("farmer", "agronomist"):
        raise ServiceError("Reports are not available to this account.", 403)
    return actor(con, user, user["role"])


def get_report(con, user, report_id):
    viewer = _viewer(con, user)
    sweep(con)
    r = _report_row(con, report_id)
    if not _can_view(con, viewer, r):
        raise ServiceError("Report not found.", 404)
    return _shape(con, r, full=True)


def list_reports(con, user, plot_id=None, limit=100):
    farmer = actor(con, user, "farmer")
    sweep(con)
    if plot_id is not None:
        rows = con.execute("SELECT * FROM reports WHERE farmer_id = %s AND plot_id = %s ORDER BY id DESC LIMIT %s",
                           (farmer["id"], plot_id, limit)).fetchall()
    else:
        rows = con.execute("SELECT * FROM reports WHERE farmer_id = %s ORDER BY id DESC LIMIT %s",
                           (farmer["id"], limit)).fetchall()
    return [_shape(con, r, full=False) for r in rows]


def image_path(con, user, report_id):
    viewer = _viewer(con, user)
    r = _report_row(con, report_id)
    if not _can_view(con, viewer, r):
        raise ServiceError("Report not found.", 404)
    path = (config.UPLOAD_DIR / r["image"]).resolve()
    if config.UPLOAD_DIR.resolve() not in path.parents or not path.is_file():
        raise ServiceError("Image file is missing.", 404)
    return path


def dashboard(con, user):
    if user["role"] == "farmer":
        farmer = actor(con, user, "farmer")
        sweep(con)
        n = lambda sql, *p: con.execute(sql, p).fetchone()["n"]                       # noqa: E731
        return {
            "role": "farmer",
            "plots": n("SELECT COUNT(*) AS n FROM plots WHERE farmer_id = %s", farmer["id"]),
            "reports": n("SELECT COUNT(*) AS n FROM reports WHERE farmer_id = %s", farmer["id"]),
            "open_consultations": n("""SELECT COUNT(*) AS n FROM reviews rv JOIN reports r ON r.id = rv.report_id
                                       WHERE r.farmer_id = %s AND rv.status IN ('awaiting','in_review')""", farmer["id"]),
            "answered_consultations": n("""SELECT COUNT(*) AS n FROM reviews rv JOIN reports r ON r.id = rv.report_id
                                           WHERE r.farmer_id = %s AND rv.status = 'answered'""", farmer["id"]),
            "recent": list_reports(con, farmer, limit=5),
            "model": {"available": classifier.status()["available"]},
        }
    if user["role"] == "agronomist":
        ag = actor(con, user, "agronomist")
        sweep(con)
        n = lambda sql, *p: con.execute(sql, p).fetchone()["n"]                       # noqa: E731
        return {
            "role": "agronomist",
            "open": n("""SELECT COUNT(*) AS n FROM reviews WHERE status IN ('awaiting','in_review')
                         AND (agronomist_id = %s OR agronomist_id IS NULL)""", ag["id"]),
            "answered": n("SELECT COUNT(*) AS n FROM reviews WHERE status = 'answered' AND agronomist_id = %s", ag["id"]),
        }
    raise ServiceError("No dashboard for this account.", 403)


# =============================================================================== consultations (farmer side)
def consult(con, user, report_id, note=None, agronomist_id=None, disagree=False):
    """The farmer asks a verified agronomist about a report (a chosen one, or else the nearest)."""
    farmer = actor(con, user, "farmer")
    r = _report_row(con, report_id)
    if r["farmer_id"] != farmer["id"]:
        raise ServiceError("Report not found.", 404)
    note = clean_text(note, "Note", max_len=1000, required=False)
    if agronomist_id is not None:
        ok = con.execute("SELECT 1 AS x FROM users WHERE id = %s AND role = 'agronomist' AND status = 'approved'",
                         (agronomist_id,)).fetchone()
        if not ok:
            raise ServiceError("That agronomist is not available.", 404)
    reason = "farmer_disagreed" if disagree else "farmer_requested"
    try:
        rv = con.execute("INSERT INTO reviews(report_id, reason, farmer_note) VALUES (%s,%s,%s) RETURNING id",
                         (report_id, reason, note)).fetchone()
    except errors.UniqueViolation:
        con.rollback()
        raise ServiceError("This report already has an open consultation.", 409)
    db.event(con, report_id, "consultation",
             f"You asked an agronomist to check this ({REASON_TEXT[reason]})." + (f" Your note: {note}" if note else ""))
    _assign(con, rv["id"], preferred_id=agronomist_id)
    return get_report(con, farmer, report_id)


# =============================================================================== agronomist side
def queue(con, user):
    """Open consultations for me (and the shared queue), then the ones I answered."""
    ag = actor(con, user, "agronomist")
    sweep(con)
    rows = con.execute(
        """SELECT rv.id AS review_id, rv.report_id, rv.status, rv.reason, rv.farmer_note, rv.created_at,
                  rv.answered_at, rv.diagnosis, rep.predicted, rep.confidence, f.name AS farmer_name,
                  f.district AS farmer_district
           FROM reviews rv JOIN reports rep ON rep.id = rv.report_id JOIN users f ON f.id = rep.farmer_id
           WHERE (rv.status IN ('awaiting','in_review') AND (rv.agronomist_id = %s OR rv.agronomist_id IS NULL))
              OR (rv.status = 'answered' AND rv.agronomist_id = %s)
           ORDER BY (rv.status = 'answered'), rv.created_at DESC LIMIT 200""", (ag["id"], ag["id"])).fetchall()
    return [{
        "review_id": r["review_id"], "report_id": r["report_id"], "status": r["status"], "reason": r["reason"],
        "farmer_note": r["farmer_note"], "created_at": ts(r["created_at"]), "answered_at": ts(r["answered_at"]),
        "farmer": {"name": r["farmer_name"], "district": r["farmer_district"]},
        "ai": {"disease_key": r["predicted"], "disease_name": _name(con, r["predicted"]), "confidence": r["confidence"]},
        "diagnosis": ({"disease_key": r["diagnosis"], "name": _name(con, r["diagnosis"])} if r["diagnosis"] else None),
        "image_url": f"/reports/{r['report_id']}/image",
    } for r in rows]


def _open_review(con, report_id):
    return con.execute("SELECT * FROM reviews WHERE report_id = %s AND status IN ('awaiting','in_review') "
                       "FOR UPDATE", (report_id,)).fetchone()


def accept(con, user, report_id):
    ag = actor(con, user, "agronomist")
    rv = _open_review(con, report_id)
    if not rv or rv["status"] != "awaiting" or rv["agronomist_id"] not in (ag["id"], None):
        raise ServiceError("This consultation is not waiting for you.", 409)
    con.execute("UPDATE reviews SET status = 'in_review', agronomist_id = %s WHERE id = %s", (ag["id"], rv["id"]))
    db.event(con, report_id, "in_review", f"{ag['name']} is looking at your report.")
    con.commit()
    return get_report(con, ag, report_id)


def decline(con, user, report_id):
    ag = actor(con, user, "agronomist")
    rv = _open_review(con, report_id)
    if not rv or rv["agronomist_id"] != ag["id"]:
        raise ServiceError("This consultation is not assigned to you.", 409)
    _exclude(con, rv["id"], ag["id"])
    db.event(con, report_id, "declined", f"{ag['name']} could not take it. Finding the next nearest agronomist.")
    _assign(con, rv["id"])
    return {"ok": True}


def reply(con, user, report_id, diagnosis, advice):
    ag = actor(con, user, "agronomist")
    if diagnosis not in CLASS_ORDER:
        raise ServiceError("Please choose one of the listed diagnoses.")
    advice = clean_text(advice, "Advice", min_len=10, max_len=2000)
    rv = _open_review(con, report_id)
    if not rv or rv["agronomist_id"] not in (ag["id"], None):
        raise ServiceError("This consultation is not assigned to you.", 409)
    con.execute("""UPDATE reviews SET status = 'answered', diagnosis = %s, advice = %s, answered_at = now(),
                   agronomist_id = %s WHERE id = %s""", (diagnosis, advice, ag["id"], rv["id"]))
    db.event(con, report_id, "agronomist_reply",
             f"{ag['name']} ({ag['district']}) answered: {_name(con, diagnosis)}.")
    con.commit()
    return get_report(con, ag, report_id)
