-- 005_chat_history.sql: Luu lich su phien chat AI Agents ben vung trong SQLite

CREATE TABLE IF NOT EXISTS ui_chat_sessions (
    id TEXT PRIMARY KEY,
    agent_key TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ui_chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    tools_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES ui_chat_sessions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ui_chat_sessions_agent
    ON ui_chat_sessions(agent_key, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_ui_chat_messages_session
    ON ui_chat_messages(session_id, id ASC);