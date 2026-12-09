"""Postgres (Supabase) storage for ROSA assessments.

Schema `rosa`, table `assessments`. Connection string comes from DATABASE_URL
(Supabase transaction pooler, port 6543). Prepared statements are disabled
because pgbouncer in transaction mode does not support them.
"""
import json
import secrets
from datetime import datetime
from typing import Optional

import psycopg
from psycopg.rows import dict_row

from config import settings

# (column, Thai/English header used by the dashboard, SQL type)
COLUMNS = [
    ("gender", "เพศ", "text"),
    ("age", "อายุ", "text"),
    ("weight", "น้ำหนัก(kg)", "text"),
    ("height", "ส่วนสูง(cm)", "text"),
    ("waist", "รอบเอว(นิ้ว)", "text"),
    ("diseases", "โรคประจำตัว", "text"),
    ("job_type", "ประเภทงาน", "text"),
    ("department", "แผนก", "text"),
    ("work_years", "อายุงาน(ปี)", "text"),
    ("work_months", "อายุงาน(เดือน)", "text"),
    ("computer_hours", "ชม.คอม/วัน", "text"),
    ("chair_height_score", "คะแนนความสูงเบาะ", "integer"),
    ("pan_depth_score", "คะแนนความลึกเบาะ", "integer"),
    ("armrest_score", "คะแนนแขนพัก", "integer"),
    ("back_support_score", "คะแนนพนักพิง", "integer"),
    ("seat_pan_combined", "คะแนนรวมA(เบาะ)", "integer"),
    ("armrest_back_combined", "คะแนนรวมA(แขน/หลัง)", "integer"),
    ("table_a_score", "คะแนนตารางA", "integer"),
    ("chair_duration", "Duration_A", "integer"),
    ("section_a_score", "คะแนนSection_A", "integer"),
    ("monitor_score", "คะแนนหน้าจอ", "integer"),
    ("phone_score", "คะแนนโทรศัพท์", "integer"),
    ("monitor_axis", "monitor_axis", "integer"),
    ("phone_axis", "phone_axis", "integer"),
    ("section_b_duration", "Duration_B", "integer"),
    ("section_b_score", "คะแนนSection_B", "integer"),
    ("mouse_score", "คะแนนเมาส์", "integer"),
    ("keyboard_score", "คะแนนคีย์บอร์ด", "integer"),
    ("mouse_axis", "mouse_axis", "integer"),
    ("keyboard_axis", "keyboard_axis", "integer"),
    ("section_c_duration", "Duration_C", "integer"),
    ("section_c_score", "คะแนนSection_C", "integer"),
    ("section_d_score", "คะแนนSection_D", "integer"),
    ("rosa_final_score", "ROSA_Final", "integer"),
    ("risk_level", "ระดับความเสี่ยง", "text"),
]

_ready = False


def _connect():
    common = dict(prepare_threshold=None, row_factory=dict_row, connect_timeout=6)  # pgbouncer tx mode
    if settings.db_host or settings.db_user or settings.db_password:
        missing = [n for n, v in (("DB_HOST", settings.db_host), ("DB_USER", settings.db_user),
                                  ("DB_PASSWORD", settings.db_password)) if not v]
        if missing:
            raise RuntimeError("missing env: " + ", ".join(missing))
        return psycopg.connect(
            host=settings.db_host.strip(), port=settings.db_port,
            user=settings.db_user.strip(), password=settings.db_password.strip(),
            dbname=settings.db_name, **common,
        )
    if not settings.database_url:
        raise RuntimeError("DB_HOST/DB_USER/DB_PASSWORD (or DATABASE_URL) is not set")
    return psycopg.connect(settings.database_url, **common)


def _ensure_schema(conn):
    global _ready
    if _ready:
        return
    cols = ",\n    ".join(f"{c} {t}" for c, _, t in COLUMNS)
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS rosa.assessments (
            row_id      text PRIMARY KEY,
            created_at  timestamptz NOT NULL DEFAULT now(),
            name        text NOT NULL,
            {cols},
            pdf_token   text NOT NULL,
            result_json jsonb NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS assessments_created_at_idx "
        "ON rosa.assessments (created_at DESC)"
    )
    conn.commit()
    _ready = True


def _num(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _txt(v) -> str:
    return "" if v is None else str(v)


def save_assessment(result: dict) -> tuple[str, str]:
    """Insert one assessment. Returns (row_id, pdf_token)."""
    p = result.get("personal", {})
    row_id = datetime.now().strftime("%Y%m%d%H%M%S") + secrets.token_hex(2)
    token = secrets.token_urlsafe(16)
    diseases = ", ".join(p.get("diseases", []) or [])
    if p.get("diseases_other"):
        diseases += (" / " if diseases else "") + p["diseases_other"]

    values = {}
    for col, _, typ in COLUMNS:
        if col == "diseases":
            values[col] = diseases
        elif col in p:
            values[col] = _txt(p.get(col))
        else:
            v = result.get(col)
            values[col] = _num(v) if typ == "integer" else _txt(v)

    stored = dict(result)
    stored["row_id"] = row_id
    names = ["row_id", "name", *values.keys(), "pdf_token", "result_json"]
    params = [row_id, _txt(p.get("name")), *values.values(), token,
              json.dumps(stored, ensure_ascii=False)]
    sql = (f"INSERT INTO rosa.assessments ({', '.join(names)}) "
           f"VALUES ({', '.join(['%s'] * len(names))})")
    with _connect() as conn:
        _ensure_schema(conn)
        conn.execute(sql, params)
        conn.commit()
    return row_id, token


def get_all_assessments() -> list:
    """Return rows keyed by the same Thai headers the dashboard already uses."""
    with _connect() as conn:
        _ensure_schema(conn)
        rows = conn.execute(
            "SELECT * FROM rosa.assessments ORDER BY created_at DESC"
        ).fetchall()
    out = []
    for r in rows:
        rec = {
            "ID": r["row_id"],
            "วันที่": r["created_at"].astimezone().strftime("%d/%m/%Y %H:%M"),
            "ชื่อ-สกุล": r["name"],
        }
        for col, header, _ in COLUMNS:
            v = r[col]
            rec[header] = "" if v is None else v
        rec["PDF_URL"] = f"/download-pdf?id={r['row_id']}&t={r['pdf_token']}"
        out.append(rec)
    return out


def get_result_for_pdf(row_id: str, token: str) -> Optional[dict]:
    with _connect() as conn:
        _ensure_schema(conn)
        r = conn.execute(
            "SELECT result_json, pdf_token FROM rosa.assessments WHERE row_id = %s",
            (row_id,),
        ).fetchone()
    if not r or not secrets.compare_digest(r["pdf_token"], token or ""):
        return None
    return r["result_json"]


# ── Image overrides (admin crop/upload; Vercel disk is read-only) ─────────────
import time as _time

_img_cache = {"t": 0.0, "names": {}}


_images_ready = False


def _ensure_images(conn):
    global _images_ready
    if _images_ready:
        return
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS rosa.images (
            name       text PRIMARY KEY,
            png        bytea NOT NULL,
            x0 integer, y0 integer, x1 integer, y1 integer,
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    conn.commit()
    _images_ready = True


def save_image(name: str, png: bytes, coords: Optional[tuple] = None) -> None:
    x0, y0, x1, y1 = coords if coords else (None, None, None, None)
    with _connect() as conn:
        _ensure_images(conn)
        conn.execute(
            """
            INSERT INTO rosa.images (name, png, x0, y0, x1, y1, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (name) DO UPDATE SET
              png = EXCLUDED.png,
              x0 = COALESCE(EXCLUDED.x0, rosa.images.x0), y0 = COALESCE(EXCLUDED.y0, rosa.images.y0),
              x1 = COALESCE(EXCLUDED.x1, rosa.images.x1), y1 = COALESCE(EXCLUDED.y1, rosa.images.y1),
              updated_at = now()
            """,
            (name, png, x0, y0, x1, y1),
        )
        conn.commit()
    _img_cache["t"] = 0.0


def image_overrides() -> dict:
    """name -> {'v': epoch, 'coords': {...} | None}. Cached 30 s; {} if DB unavailable."""
    if _time.time() - _img_cache["t"] < 30:
        return _img_cache["names"]
    try:
        with _connect() as conn:
            _ensure_images(conn)
            rows = conn.execute(
                "SELECT name, x0, y0, x1, y1, extract(epoch from updated_at)::bigint AS v FROM rosa.images"
            ).fetchall()
        names = {}
        for r in rows:
            c = None if r["x0"] is None else {"x0": r["x0"], "y0": r["y0"], "x1": r["x1"], "y1": r["y1"]}
            names[r["name"]] = {"v": int(r["v"]), "coords": c}
        _img_cache.update(t=_time.time(), names=names)
    except Exception as e:
        print(f"image_overrides error: {e}")
        _img_cache.update(t=_time.time() - 20, names=_img_cache["names"])
    return _img_cache["names"]


def get_image(name: str) -> Optional[bytes]:
    if name not in image_overrides():
        return None
    with _connect() as conn:
        r = conn.execute("SELECT png FROM rosa.images WHERE name = %s", (name,)).fetchone()
    return bytes(r["png"]) if r else None
