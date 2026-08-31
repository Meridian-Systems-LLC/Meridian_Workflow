# Meridian Board

A standalone work tracker for Meridian only — new / needs refinement / in
progress / completed, with a `blocker` flag on any card. This is a
Meridian-specific copy of the same board feature built into BLECHE
(Austin's personal command center); kept separate on purpose so Meridian's
tracker doesn't share a database with Austin's personal life-tracking data,
and so it's easy to hand off if Meridian ever gets a second person on it.

Per standing rule: no more one-off .docx plans for Meridian — actionable
work becomes a card here instead (`POST /board/items`).

## Stack
Python 3.11+, FastAPI, Postgres. No LLM key, deterministic CRUD only —
same free-tier pattern as BLECHE.

## Deploy (Render + Neon, $0/mo)
1. Create a free Postgres project on neon.tech, run `db/schema.sql`
   against it, copy the pooled connection string (with `?sslmode=require`)
   into `.env` as `DATABASE_URL`.
2. On render.com: New + -> Blueprint -> point at this repo (once pushed to
   GitHub, e.g. `meridian-board` in the Meridian org) -> it reads
   `render.yaml` -> set `DATABASE_URL` in the dashboard (marked
   `sync: false`, not committed) -> deploy.
3. Once live, the board is at `<your-render-url>/board`.

## Local dev
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Then open `http://localhost:8000/board`.
