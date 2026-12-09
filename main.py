from fastapi import FastAPI, Request, Form, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from datetime import datetime
from pathlib import Path
import json, os, re, tempfile, io, traceback

CROPS_CONFIG = Path("config/crops.json")
FULL_PAGE    = Path("static/images/rosa/page_1_full.png")
ROSA_IMG_DIR = Path("static/images/rosa")

def _load_crops():
    if CROPS_CONFIG.exists():
        return json.loads(CROPS_CONFIG.read_text("utf-8"))
    return {}

def _save_crops(data: dict):
    CROPS_CONFIG.parent.mkdir(exist_ok=True)
    CROPS_CONFIG.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")

from config import settings
from services.rosa_scorer import calculate_rosa, matrices
from services.db_service import (save_assessment, get_all_assessments, get_result_for_pdf,
                                 save_image, get_image, image_overrides)
from services.pdf_service import generate_pdf

app = FastAPI(title=settings.app_title, version=settings.app_version)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def _resp(request, name, ctx=None):
    context = {"request": request, "title": settings.app_title}
    if ctx:
        context.update(ctx)
    return templates.TemplateResponse(request=request, name=name, context=context)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return _resp(request, "home.html")


@app.get("/assess", response_class=HTMLResponse)
async def assess_form(request: Request):
    return _resp(request, "home.html")


@app.post("/submit", response_class=JSONResponse)
async def submit_assessment(request: Request):
    data = await request.json()
    personal = data.get("personal", {})
    chair = data.get("chair", {})
    monitor_phone = data.get("monitor_phone", {})
    mouse_keyboard = data.get("mouse_keyboard", {})

    scorer_input = {**chair, **monitor_phone, **mouse_keyboard}
    scores = calculate_rosa(scorer_input)

    result = {
        "personal": personal,
        **scores,
        "timestamp": datetime.now().isoformat(),
    }

    # Save to Postgres (PDF is generated on demand from the stored result)
    row_id, pdf_token = "", ""
    try:
        row_id, pdf_token = save_assessment(result)
    except Exception as e:
        print(f"DB error: {e}\n{traceback.format_exc()}")

    result["row_id"] = row_id
    result["pdf_url"] = f"/download-pdf?id={row_id}&t={pdf_token}" if row_id else ""

    return JSONResponse(content=result)


@app.get("/result", response_class=HTMLResponse)
async def result_page(request: Request):
    return _resp(request, "home.html")


@app.get("/download-pdf")
async def download_pdf(id: str = "", t: str = ""):
    try:
        stored = get_result_for_pdf(id, t)
    except Exception as e:
        print(f"PDF fetch error: {e}")
        raise HTTPException(503, "Database unavailable")
    if not stored:
        raise HTTPException(404, "PDF not found")
    path = generate_pdf(stored)
    try:
        with open(path, "rb") as f:
            data = f.read()
    finally:
        try: os.remove(path)
        except OSError: pass
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="ROSA_{id}.pdf"'})


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, pw: str = ""):
    return _resp(request, "home.html")

@app.get("/data/dashboard")
async def api_dashboard(pw: str = ""):
    if pw != settings.admin_password:
        raise HTTPException(403, "Unauthorized")
    records = []
    try:
        records = get_all_assessments()
    except Exception as e:
        print(f"Dashboard fetch error: {e}\n{traceback.format_exc()}")
    return JSONResponse(content=records)

@app.get("/data/crops")
async def api_crops(pw: str = ""):
    if pw != settings.admin_password:
        raise HTTPException(403, "Unauthorized")
    crops = _load_crops()
    for n, o in image_overrides().items():
        if n in crops and o["coords"]:
            crops[n].update(o["coords"])
    return JSONResponse(content={"crops": crops, "has_pdf": FULL_PAGE.exists()})


@app.get("/data/tables")
async def api_tables():
    return JSONResponse(content=matrices())


@app.get("/data/image-version")
async def api_image_version():
    max_mtime = 0
    for f in ROSA_IMG_DIR.glob("*.png"):
        mtime = f.stat().st_mtime
        if mtime > max_mtime:
            max_mtime = mtime
    for o in image_overrides().values():
        max_mtime = max(max_mtime, o["v"])
    return JSONResponse({"v": int(max_mtime)})


@app.get("/img/{name}.png")
async def rosa_image(name: str):
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise HTTPException(404)
    data = None
    try:
        data = get_image(name)
    except Exception as e:
        print(f"image db error: {e}")
    if data:
        return Response(data, media_type="image/png", headers={"Cache-Control": "public, max-age=60"})
    p = ROSA_IMG_DIR / f"{name}.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/health/db")
async def health_db(pw: str = ""):
    import time
    if pw != settings.admin_password:
        raise HTTPException(403, "Unauthorized")
    out = {"has_db_split": bool(settings.db_host and settings.db_user and settings.db_password), "has_database_url": bool(settings.database_url), "db_user": settings.db_user, "db_host": settings.db_host}
    try:
        from services import db_service as d
        t0 = time.time()
        conn = d._connect()
        out["connect_ms"] = int((time.time() - t0) * 1000)
        t1 = time.time(); conn.execute("select 1"); out["query_ms"] = int((time.time() - t1) * 1000)
        t2 = time.time(); d._ensure_schema(conn); d._ensure_images(conn); out["ensure_ms"] = int((time.time() - t2) * 1000)
        t3 = time.time(); conn.execute("select count(*) from rosa.assessments").fetchone(); out["count_ms"] = int((time.time() - t3) * 1000)
        conn.close()
        out["ok"] = True
    except Exception as e:
        out["ok"] = False
        out["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    t4 = time.time()
    try:
        from PIL import Image as _PIL
        _PIL.open(FULL_PAGE).load(); out["image_load_ms"] = int((time.time() - t4) * 1000)
    except Exception as e:
        out["image_error"] = f"{type(e).__name__}: {str(e)[:120]}"
    return out


@app.get("/health")
async def health():
    return {"status": "ok", "version": settings.app_version}


# ── Admin: Image Manager ─────────────────────────────────────────────────────

@app.get("/admin-images", response_class=HTMLResponse)
@app.get("/admin/images", response_class=HTMLResponse)
async def admin_images_page(request: Request, pw: str = ""):
    return _resp(request, "home.html")


@app.post("/admin/images/recrop")
async def admin_recrop(request: Request):
    body = await request.json()
    if body.get("pw") != settings.admin_password:
        raise HTTPException(403, "Unauthorized")
    name = body["name"]
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise HTTPException(400, "Invalid name")
    x0, y0, x1, y1 = int(body["x0"]), int(body["y0"]), int(body["x1"]), int(body["y1"])
    if not FULL_PAGE.exists():
        raise HTTPException(400, "Full page image missing — run extract_images.py first")
    from PIL import Image as _PIL
    img = _PIL.open(FULL_PAGE)
    W, H = img.size
    x0, x1 = max(0, x0), min(W, x1)
    y0, y1 = max(0, y0), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        raise HTTPException(400, "Invalid crop region")
    buf = io.BytesIO()
    img.crop((x0, y0, x1, y1)).save(buf, "PNG")
    save_image(name, buf.getvalue(), (x0, y0, x1, y1))
    ts = int(datetime.now().timestamp())
    return JSONResponse({"ok": True, "src": f"/img/{name}.png?t={ts}"})


@app.post("/admin/images/upload")
async def admin_upload_image(pw: str = Form(...), name: str = Form(...),
                              file: UploadFile = File(...)):
    if pw != settings.admin_password:
        raise HTTPException(403, "Unauthorized")
    if file.content_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(400, "Only PNG/JPEG/WebP")
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise HTTPException(400, "Invalid name")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 5 MB)")
    from PIL import Image as _PIL
    img = _PIL.open(io.BytesIO(content)).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    save_image(name, buf.getvalue())
    ts = int(datetime.now().timestamp())
    return JSONResponse({"ok": True, "src": f"/img/{name}.png?t={ts}"})
