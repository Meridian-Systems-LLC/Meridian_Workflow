"""Meridian work board API.

Standalone copy of BLECHE's board_items feature, scoped to Meridian only.
Deterministic CRUD, no LLM calls, no per-request cost.
"""

import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import psycopg
from pydantic import BaseModel

DATABASE_URL = os.environ.get("DATABASE_URL", "")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

app = FastAPI(title="Meridian Board", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

STATUSES = {"new", "needs_refinement", "in_progress", "completed"}
COLUMNS = ["id", "title", "status", "notes", "blocker", "priority", "source", "created_at", "updated_at", "completed_at"]


def db():
    if not DATABASE_URL:
        raise HTTPException(500, "DATABASE_URL not set")
    return psycopg.connect(DATABASE_URL)


def _row_to_dict(r):
    d = dict(zip(COLUMNS, r))
    for k in ("created_at", "updated_at", "completed_at"):
        if d[k] is not None:
            d[k] = d[k].isoformat()
    return d


class BoardItemIn(BaseModel):
    title: str
    status: str = "new"
    notes: str | None = None
    blocker: str | None = None
    priority: int = 0
    source: str = "manual"


class BoardItemUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    notes: str | None = None
    blocker: str | None = None
    priority: int | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/board/items")
def create_board_item(item: BoardItemIn):
    if item.status not in STATUSES:
        raise HTTPException(422, f"Unknown status: {item.status}")
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO board_items (title, status, notes, blocker, priority, source) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (item.title, item.status, item.notes, item.blocker, item.priority, item.source),
        )
        (item_id,) = cur.fetchone()
        conn.commit()
    return {"id": item_id, "status": item.status}


@app.get("/board/items")
def list_board_items(status: str | None = None):
    q = f"SELECT {', '.join(COLUMNS)} FROM board_items WHERE true"
    params: list = []
    if status:
        q += " AND status = %s"
        params.append(status)
    q += " ORDER BY status, priority DESC, id"
    with db() as conn, conn.cursor() as cur:
        cur.execute(q, params)
        rows = cur.fetchall()
    return [_row_to_dict(r) for r in rows]


@app.patch("/board/items/{item_id}")
def update_board_item(item_id: int, entry: BoardItemUpdate):
    data = entry.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(422, "No fields to update")
    if "status" in data and data["status"] not in STATUSES:
        raise HTTPException(422, f"Unknown status: {data['status']}")
    fields = [f"{key} = %s" for key in data]
    params = list(data.values())
    fields.append("updated_at = now()")
    if data.get("status") == "completed":
        fields.append("completed_at = now()")
    with db() as conn, conn.cursor() as cur:
        cur.execute(f"UPDATE board_items SET {', '.join(fields)} WHERE id = %s RETURNING id", [*params, item_id])
        row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(404, "No board item with that id")
    return {"id": item_id, "status": "updated"}


@app.delete("/board/items/{item_id}")
def delete_board_item(item_id: int):
    with db() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM board_items WHERE id = %s RETURNING id", (item_id,))
        row = cur.fetchone()
        conn.commit()
    if not row:
        raise HTTPException(404, "No board item with that id")
    return {"id": item_id, "status": "deleted"}


@app.get("/board")
def board_page():
    return FileResponse(
        os.path.join(STATIC_DIR, "board.html"),
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )
