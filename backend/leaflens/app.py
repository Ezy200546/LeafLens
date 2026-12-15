"""LeafLens REST API (FastAPI). The Expo mobile app talks to these routes.

Every route that needs a login depends on `current_user`, which re-checks the account in the database on
every request. Role checks live in `farmer_only` / `agronomist_only` / `admin_only` AND again inside the
service functions.
"""
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import Depends, FastAPI, File, Form, Header, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict

from . import accounts, classifier, config, db, districts, plots, reports
from .common import ServiceError


# ----------------------------------------------------------------------------- database access
def get_con():
    """One database connection per request: commit on success, roll back on error."""
    con = db.connect()
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    con = db.connect()
    try:
        db.init(con)
        note = db.ensure_admin(con)
        if note:
            print(note)
    finally:
        con.close()
    yield


app = FastAPI(title="LeafLens API", version="2.0", lifespan=lifespan)
# A native mobile app does not need CORS; this only helps if someone opens the API from a browser.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(ServiceError)
async def service_error(_: Request, e: ServiceError):
    body = {"detail": str(e), "code": e.code, **e.extra}
    return JSONResponse(body, status_code=e.status)


@app.exception_handler(classifier.ModelUnavailable)
async def model_error(_: Request, e: classifier.ModelUnavailable):
    return JSONResponse({"detail": "The disease detection model is not available yet.",
                         "code": "model_unavailable", "missing": e.missing}, status_code=503)


# ----------------------------------------------------------------------------- auth dependencies
def current_user(authorization: Optional[str] = Header(default=None), con=Depends(get_con)):
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    return accounts.authenticate(con, token)


def _role(role):
    def dep(user=Depends(current_user)):
        if user["role"] != role:
            names = {"farmer": "farmers", "agronomist": "verified agronomists", "admin": "administrators"}
            raise ServiceError(f"This action is only for {names[role]}.", 403)
        return user
    return dep


farmer_only = _role("farmer")
agronomist_only = _role("agronomist")
admin_only = _role("admin")


# ----------------------------------------------------------------------------- request models
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")        # unknown fields (e.g. "role") are rejected


class FarmerRegistration(Strict):
    name: Any = None
    email: Any = None
    password: Any = None
    phone: Any = None
    district: Any = None
    village: Any = None
    farmer_id_number: Any = None


class Login(Strict):
    email: Any = None
    password: Any = None


class PlotIn(Strict):
    name: Any = None
    area_hectares: Any = None
    rice_variety: Any = None
    growth_stage: Any = None
    planting_date: Any = None
    district: Any = None
    village: Any = None
    notes: Any = None
    status: Any = None


class ConsultIn(Strict):
    note: Any = None
    agronomist_id: Optional[int] = None
    disagree: bool = False


class ReplyIn(Strict):
    diagnosis: Any = None
    advice: Any = None


class ReasonIn(Strict):
    reason: Any = None


# ----------------------------------------------------------------------------- public
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/districts")
def list_districts():
    return {"districts": districts.names()}


@app.get("/model/status")
def model_status():
    """Tells the app whether real detection is possible (and what is missing if it is not)."""
    return classifier.status()


# ----------------------------------------------------------------------------- auth
@app.post("/auth/register/farmer", status_code=201)
def register_farmer(body: FarmerRegistration, con=Depends(get_con)):
    token, user = accounts.register_farmer(con, **body.model_dump())
    return {"token": token, "user": user}


@app.post("/auth/register/agronomist", status_code=201)
async def register_agronomist(
        name: str = Form(""), email: str = Form(""), password: str = Form(""), phone: str = Form(""),
        district: str = Form(""), qualification: str = Form(""), institution: str = Form(""),
        experience_years: str = Form(""), bio: str = Form(""), document: UploadFile = File(...),
        con=Depends(get_con)):
    data = await document.read(config.MAX_DOCUMENT_BYTES + 1)
    return accounts.apply_as_agronomist(con, name, email, password, phone, district, qualification,
                                        institution, experience_years, bio, data, document.filename or "document")


@app.post("/auth/login")
def login(body: Login, con=Depends(get_con)):
    token, user = accounts.login(con, body.email, body.password)
    return {"token": token, "user": user}


@app.get("/me")
def me(user=Depends(current_user)):
    return {"user": accounts.public_user(user)}


@app.get("/dashboard")
def dashboard(user=Depends(current_user), con=Depends(get_con)):
    return reports.dashboard(con, user)


# ----------------------------------------------------------------------------- treatments (any logged-in user)
@app.get("/treatments")
def treatments(user=Depends(current_user), con=Depends(get_con)):
    return {"treatments": reports.list_treatments(con)}


@app.get("/treatments/{key}")
def treatment(key: str, user=Depends(current_user), con=Depends(get_con)):
    return reports.get_treatment(con, key)


# ----------------------------------------------------------------------------- plots (farmer)
@app.get("/plots")
def plots_list(user=Depends(farmer_only), con=Depends(get_con)):
    return {"plots": plots.list_plots(con, user)}


@app.post("/plots", status_code=201)
def plots_create(body: PlotIn, user=Depends(farmer_only), con=Depends(get_con)):
    return plots.create(con, user, body.model_dump(exclude_unset=True))


@app.get("/plots/{plot_id}")
def plots_get(plot_id: int, user=Depends(farmer_only), con=Depends(get_con)):
    return plots.get(con, user, plot_id)


@app.patch("/plots/{plot_id}")
def plots_update(plot_id: int, body: PlotIn, user=Depends(farmer_only), con=Depends(get_con)):
    return plots.update(con, user, plot_id, body.model_dump(exclude_unset=True))


@app.delete("/plots/{plot_id}")
def plots_delete(plot_id: int, user=Depends(farmer_only), con=Depends(get_con)):
    plots.delete(con, user, plot_id)
    return {"ok": True}


# ----------------------------------------------------------------------------- reports (detection + history)
@app.post("/reports", status_code=201)
async def reports_create(file: UploadFile = File(...), plot_id: Optional[int] = Form(None),
                         notes: Optional[str] = Form(None),
                         user=Depends(farmer_only), con=Depends(get_con)):
    data = await file.read(config.MAX_IMAGE_BYTES + 1)
    if len(data) > config.MAX_IMAGE_BYTES:
        raise ServiceError(f"The photo is larger than {config.MAX_IMAGE_BYTES // (1024 * 1024)} MB.", 413)
    return reports.create_report(con, user, data, plot_id=plot_id, notes=notes)


@app.get("/reports")
def reports_list(plot_id: Optional[int] = None, user=Depends(farmer_only), con=Depends(get_con)):
    return {"reports": reports.list_reports(con, user, plot_id=plot_id)}


@app.get("/reports/{report_id}")
def reports_get(report_id: int, user=Depends(current_user), con=Depends(get_con)):
    return reports.get_report(con, user, report_id)


@app.get("/reports/{report_id}/image")
def reports_image(report_id: int, user=Depends(current_user), con=Depends(get_con)):
    return FileResponse(reports.image_path(con, user, report_id), media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=3600"})


@app.post("/reports/{report_id}/consult")
def reports_consult(report_id: int, body: ConsultIn, user=Depends(farmer_only), con=Depends(get_con)):
    return reports.consult(con, user, report_id, note=body.note, agronomist_id=body.agronomist_id,
                           disagree=body.disagree)


@app.get("/agronomists")
def agronomists(user=Depends(farmer_only), con=Depends(get_con)):
    return {"agronomists": accounts.verified_agronomists(con, user)}


# ----------------------------------------------------------------------------- agronomist
@app.get("/agronomist/queue")
def agronomist_queue(user=Depends(agronomist_only), con=Depends(get_con)):
    return {"items": reports.queue(con, user)}


@app.post("/reports/{report_id}/review/accept")
def review_accept(report_id: int, user=Depends(agronomist_only), con=Depends(get_con)):
    return reports.accept(con, user, report_id)


@app.post("/reports/{report_id}/review/decline")
def review_decline(report_id: int, user=Depends(agronomist_only), con=Depends(get_con)):
    return reports.decline(con, user, report_id)


@app.post("/reports/{report_id}/review/reply")
def review_reply(report_id: int, body: ReplyIn, user=Depends(agronomist_only), con=Depends(get_con)):
    return reports.reply(con, user, report_id, body.diagnosis, body.advice)


# ----------------------------------------------------------------------------- admin
@app.get("/admin/applications")
def admin_applications(status: Optional[str] = None, user=Depends(admin_only), con=Depends(get_con)):
    return {"applications": accounts.list_applications(con, user, status)}


@app.get("/admin/applications/{agronomist_id}")
def admin_application(agronomist_id: int, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.get_application(con, user, agronomist_id)


@app.post("/admin/applications/{agronomist_id}/approve")
def admin_approve(agronomist_id: int, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.approve(con, user, agronomist_id)


@app.post("/admin/applications/{agronomist_id}/reject")
def admin_reject(agronomist_id: int, body: ReasonIn, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.reject(con, user, agronomist_id, body.reason)


@app.post("/admin/agronomists/{agronomist_id}/suspend")
def admin_suspend(agronomist_id: int, body: ReasonIn, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.suspend(con, user, agronomist_id, body.reason)


@app.post("/admin/agronomists/{agronomist_id}/reactivate")
def admin_reactivate(agronomist_id: int, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.reactivate(con, user, agronomist_id)


@app.post("/admin/applications/{agronomist_id}/document-link")
def admin_document_link(agronomist_id: int, user=Depends(admin_only), con=Depends(get_con)):
    return accounts.document_link(con, user, agronomist_id)


@app.get("/documents/{token}")
def document(token: str, con=Depends(get_con)):
    """Opened in the phone's browser from a short-lived link that only an administrator can create."""
    path, name, mime = accounts.document_by_token(con, token)
    return FileResponse(path, media_type=mime, filename=name,
                        headers={"Cache-Control": "no-store", "Content-Disposition": f'inline; filename="{path.name}"'})
