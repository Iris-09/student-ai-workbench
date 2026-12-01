-- Migration 002: Bo sung bang handoff_logs de theo doi va chong nhap trung bao cao tien do (M2)

CREATE TABLE IF NOT EXISTS handoff_logs (
    report_id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    source_agent TEXT NOT NULL,
    milestone TEXT,
    progress_percent INTEGER
        CHECK(progress_percent IS NULL OR (progress_percent BETWEEN 0 AND 100)),
    payload_json TEXT NOT NULL,
    import_status TEXT NOT NULL CHECK(import_status IN ('accepted', 'rejected')),
    error_message TEXT,
    imported_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_handoff_workspace ON handoff_logs(workspace_id);
CREATE INDEX IF NOT EXISTS idx_handoff_imported_at ON handoff_logs(imported_at);