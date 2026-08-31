"""Meridian work board API.

Standalone copy of BLECHE's board_items feature, scoped to Meridian only.
Deterministic CRUD, no LLM calls. Runs on AWS Lambda (via Mangum) behind
API Gateway, backed by DynamoDB — no server, no separate database service.
"""

import os
import uuid
from datetime import datetime, timezone

import boto3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from mangum import Mangum
from pydantic import BaseModel

TABLE_NAME = os.environ.get("TABLE_NAME", "meridian-board-items")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

app = FastAPI(title="Meridian Board", version="0.2.0")

STATUSES = {"new", "needs_refinement", "in_progress", "completed"}

_dynamodb = None


def table():
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb")
    return _dynamodb.Table(TABLE_NAME)


def _now():
    return datetime.now(timezone.utc).isoformat()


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
    now = _now()
    row = {
        "id": uuid.uuid4().hex,
        "title": item.title,
        "status": item.status,
        "notes": item.notes,
        "blocker": item.blocker,
        "priority": item.priority,
        "source": item.source,
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
    }
    row = {k: v for k, v in row.items() if v is not None}
    table().put_item(Item=row)
    return {"id": row["id"], "status": row["status"]}


@app.get("/board/items")
def list_board_items(status: str | None = None):
    resp = table().scan()
    items = resp.get("Items", [])
    while "LastEvaluatedKey" in resp:
        resp = table().scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items.extend(resp.get("Items", []))
    if status:
        items = [i for i in items if i.get("status") == status]
    items.sort(key=lambda i: (i.get("status", ""), -int(i.get("priority", 0)), i.get("id", "")))
    return items


@app.patch("/board/items/{item_id}")
def update_board_item(item_id: str, entry: BoardItemUpdate):
    data = entry.model_dump(exclude_unset=True)
    if not data:
        raise HTTPException(422, "No fields to update")
    if "status" in data and data["status"] not in STATUSES:
        raise HTTPException(422, f"Unknown status: {data['status']}")

    existing = table().get_item(Key={"id": item_id}).get("Item")
    if not existing:
        raise HTTPException(404, "No board item with that id")

    data["updated_at"] = _now()
    if data.get("status") == "completed":
        data["completed_at"] = _now()

    update_expr = "SET " + ", ".join(f"#{k} = :{k}" for k in data)
    table().update_item(
        Key={"id": item_id},
        UpdateExpression=update_expr,
        ExpressionAttributeNames={f"#{k}": k for k in data},
        ExpressionAttributeValues={f":{k}": v for k, v in data.items()},
    )
    return {"id": item_id, "status": "updated"}


@app.delete("/board/items/{item_id}")
def delete_board_item(item_id: str):
    existing = table().get_item(Key={"id": item_id}).get("Item")
    if not existing:
        raise HTTPException(404, "No board item with that id")
    table().delete_item(Key={"id": item_id})
    return {"id": item_id, "status": "deleted"}


@app.get("/board")
def board_page():
    return FileResponse(
        os.path.join(STATIC_DIR, "board.html"),
        headers={"Cache-Control": "no-cache, must-revalidate"},
    )


handler = Mangum(app)
