"""Plot management: a farmer's rice fields."""
import datetime

from psycopg import errors

from . import districts
from .common import ServiceError, actor, clean_text, iso_date, ts

GROWTH_STAGES = ["nursery", "transplanting", "tillering", "panicle_initiation",
                 "flowering", "grain_filling", "ripening", "harvested"]
PLOT_STATUSES = ["active", "fallow", "harvested"]
FIELDS = ("name", "area_hectares", "rice_variety", "growth_stage", "planting_date", "district",
          "village", "notes", "status")

_SELECT = """
SELECT p.*, COALESCE(r.n, 0) AS report_count, r.last_report_at
FROM plots p
LEFT JOIN (SELECT plot_id, COUNT(*) AS n, MAX(created_at) AS last_report_at
           FROM reports GROUP BY plot_id) r ON r.plot_id = p.id
"""


def _shape(r):
    return {
        "id": r["id"], "name": r["name"], "area_hectares": float(r["area_hectares"]),
        "rice_variety": r["rice_variety"], "growth_stage": r["growth_stage"],
        "planting_date": iso_date(r["planting_date"]), "district": r["district"], "village": r["village"],
        "notes": r["notes"], "status": r["status"], "created_at": ts(r["created_at"]),
        "updated_at": ts(r["updated_at"]), "report_count": int(r["report_count"]),
        "last_report_at": ts(r["last_report_at"]),
    }


def _validate(data, partial):
    """Return a dict of cleaned values for the fields present in `data`."""
    unknown = set(data) - set(FIELDS)
    if unknown:
        raise ServiceError("Unknown field: " + ", ".join(sorted(unknown)))
    out = {}
    if not partial or "name" in data:
        out["name"] = clean_text(data.get("name"), "Plot name", max_len=80)
    if not partial or "area_hectares" in data:
        try:
            area = round(float(data.get("area_hectares")), 2)
        except (TypeError, ValueError):
            raise ServiceError("Area must be a number (hectares).")
        if not 0 < area <= 100000:
            raise ServiceError("Area must be greater than 0 hectares.")
        out["area_hectares"] = area
    if "rice_variety" in data:
        out["rice_variety"] = clean_text(data["rice_variety"], "Rice variety", max_len=60, required=False)
    if "growth_stage" in data:
        stage = data["growth_stage"] or None
        if stage is not None and stage not in GROWTH_STAGES:
            raise ServiceError("Unknown growth stage.")
        out["growth_stage"] = stage
    if "planting_date" in data:
        raw = (data["planting_date"] or "").strip() if isinstance(data["planting_date"], str) else data["planting_date"]
        if raw:
            try:
                d = datetime.date.fromisoformat(raw)
            except (TypeError, ValueError):
                raise ServiceError("Planting date must look like 2026-07-15.")
            if d < datetime.date(2000, 1, 1) or d > datetime.date.today() + datetime.timedelta(days=60):
                raise ServiceError("Planting date is not realistic.")
            out["planting_date"] = d.isoformat()
        else:
            out["planting_date"] = None
    if "district" in data:
        if data["district"]:
            found = districts.lookup(data["district"])
            if not found:
                raise ServiceError("Please choose the district from the list.")
            out["district"] = found[0]
        else:
            out["district"] = None
    if "village" in data:
        out["village"] = clean_text(data["village"], "Village", max_len=100, required=False)
    if "notes" in data:
        out["notes"] = clean_text(data["notes"], "Notes", max_len=500, required=False)
    if "status" in data:
        if data["status"] not in PLOT_STATUSES:
            raise ServiceError("Unknown plot status.")
        out["status"] = data["status"]
    return out


def create(con, user, data):
    farmer = actor(con, user, "farmer")
    v = _validate(data, partial=False)
    v.setdefault("status", "active")
    cols = list(v)
    try:
        row = con.execute(
            f"INSERT INTO plots(farmer_id, {', '.join(cols)}) VALUES (%s, {', '.join(['%s'] * len(cols))}) RETURNING id",
            [farmer["id"]] + [v[c] for c in cols]).fetchone()
    except errors.UniqueViolation:
        con.rollback()
        raise ServiceError("You already have a plot with that name.", 409)
    con.commit()
    return get(con, farmer, row["id"])


def list_plots(con, user):
    farmer = actor(con, user, "farmer")
    rows = con.execute(_SELECT + " WHERE p.farmer_id = %s ORDER BY p.created_at DESC, p.id DESC", (farmer["id"],))
    return [_shape(r) for r in rows]


def get(con, user, plot_id):
    farmer = actor(con, user, "farmer")
    r = con.execute(_SELECT + " WHERE p.id = %s AND p.farmer_id = %s", (plot_id, farmer["id"])).fetchone()
    if not r:
        raise ServiceError("Plot not found.", 404)
    return _shape(r)


def update(con, user, plot_id, data):
    farmer = actor(con, user, "farmer")
    get(con, farmer, plot_id)                          # 404 if it is not this farmer's plot
    v = _validate(data, partial=True)
    if not v:
        raise ServiceError("Nothing to change.")
    sets = ", ".join(f"{c} = %s" for c in v)
    try:
        con.execute(f"UPDATE plots SET {sets}, updated_at = now() WHERE id = %s AND farmer_id = %s",
                    [v[c] for c in v] + [plot_id, farmer["id"]])
    except errors.UniqueViolation:
        con.rollback()
        raise ServiceError("You already have a plot with that name.", 409)
    con.commit()
    return get(con, farmer, plot_id)


def delete(con, user, plot_id):
    """Delete a plot. Its reports are kept in the history (they just lose the plot link)."""
    farmer = actor(con, user, "farmer")
    get(con, farmer, plot_id)
    con.execute("DELETE FROM plots WHERE id = %s AND farmer_id = %s", (plot_id, farmer["id"]))
    con.commit()
    return {"ok": True}
