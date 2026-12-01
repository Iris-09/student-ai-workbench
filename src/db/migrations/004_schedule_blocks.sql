-- Migration 004: Tao bang schedule_blocks quan ly lich hoc va dong bo Google Calendar (M5)

CREATE TABLE IF NOT EXISTS schedule_blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    notes TEXT,
    sync_status TEXT NOT NULL DEFAULT 'local_only'
        CHECK(sync_status IN ('local_only', 'synced', 'cancelled')),
    google_event_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_schedule_workspace ON schedule_blocks(workspace_id);
CREATE INDEX IF NOT EXISTS idx_schedule_time ON schedule_blocks(start_time, end_time);