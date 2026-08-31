-- Meridian work board (Postgres). Standalone copy of BLECHE's board_items
-- table, scoped to Meridian only — no domain column, since everything in
-- this database is Meridian by definition.
--
-- `blocker` is a flag on any card, not its own status column — freeform
-- text naming what's stopping that specific card from advancing right now.
-- Cleared (NULL) once resolved. A card can be "in_progress AND blocked"
-- without leaving its column.
CREATE TABLE board_items (
  id            SERIAL PRIMARY KEY,
  title         TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'needs_refinement', 'in_progress', 'completed')),
  notes         TEXT,
  blocker       TEXT,
  priority      SMALLINT NOT NULL DEFAULT 0,  -- manual ordering within a column, higher sorts first
  source        TEXT NOT NULL DEFAULT 'manual',
  created_at    TIMESTAMPTZ DEFAULT now(),
  updated_at    TIMESTAMPTZ DEFAULT now(),
  completed_at  TIMESTAMPTZ
);

CREATE INDEX idx_board_items_status ON board_items(status, priority DESC, id);
