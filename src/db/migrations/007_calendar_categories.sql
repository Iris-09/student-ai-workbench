CREATE TABLE IF NOT EXISTS calendar_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color_hex TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS google_event_categories (
    google_event_id TEXT PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES calendar_categories(id) ON DELETE CASCADE,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

ALTER TABLE schedule_blocks
ADD COLUMN category_id INTEGER REFERENCES calendar_categories(id) ON DELETE SET NULL;

INSERT OR IGNORE INTO calendar_categories (name, color_hex, sort_order) VALUES
    ('Study & Work', '#2383E2', 1),
    ('Classes & Meetings', '#9A6DD7', 2),
    ('Skills & Hobbies', '#2E9E6B', 3),
    ('Daily & Outdoor', '#E08A3C', 4),
    ('Important', '#E05252', 5);