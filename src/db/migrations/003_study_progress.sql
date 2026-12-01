-- Migration 003: Tao bang study_progress theo doi tien do tung chuong cho Subject Workspaces (M3)

CREATE TABLE IF NOT EXISTS study_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    chapter_code TEXT NOT NULL,
    chapter_title TEXT NOT NULL,
    mastery_status TEXT NOT NULL DEFAULT 'not_started'
        CHECK(mastery_status IN ('not_started', 'reading', 'practicing', 'reviewed', 'mastered')),
    weak_points TEXT,
    last_studied_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE(workspace_id, chapter_code)
);

CREATE INDEX IF NOT EXISTS idx_study_progress_workspace ON study_progress(workspace_id);