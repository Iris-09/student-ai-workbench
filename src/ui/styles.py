from __future__ import annotations

import html
from typing import Any

import streamlit as st

PRIORITY_LABELS = {
    "urgent": ("Khẩn cấp", "tag-urgent"),
    "high": ("Cao", "tag-high"),
    "medium": ("Trung bình", "tag-medium"),
    "low": ("Thấp", "tag-low"),
}

STATUS_LABELS = {
    "todo": ("Cần làm", "tag-todo"),
    "in_progress": ("Đang làm", "tag-progress"),
    "blocked": ("Đang vướng", "tag-blocked"),
    "done": ("Hoàn thành", "tag-done"),
}

WORKSPACE_ICONS = {
    "proj_smart_photobooth": "📸",
    "proj_embedded_design": "🔌",
    "course_main_subject": "📚",
}


def apply_notion_theme() -> None:
    """Ap dung CSS toi gian, phang va thoang theo phong cach Notion."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: #37352F;
        }

        header[data-testid="stHeader"] {
            background: transparent;
        }
        [data-testid="stDecoration"], .stAppDeployButton {
            display: none;
        }
            [data-testid="InputInstructions"] {
            display: none !important;
        }

        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 3rem;
            max-width: 1120px;
        }

        /* Sidebar phang, vien manh */
        section[data-testid="stSidebar"] {
            background-color: #F7F7F5;
            border-right: 1px solid #ECEBE7;
        }
        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
        }
        section[data-testid="stSidebar"] .stButton > button {
            width: 100%;
            justify-content: flex-start !important;
            text-align: left !important;
            background-color: transparent;
            color: #5C5A55;
            border: none !important;
            border-radius: 6px;
            padding: 0.42rem 0.65rem;
            font-size: 0.9rem;
            font-weight: 500;
            box-shadow: none !important;
            transition: background-color 0.12s ease, color 0.12s ease;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background-color: #ECEBE7;
            color: #37352F;
        }
        section[data-testid="stSidebar"] button[kind="primary"],
        section[data-testid="stSidebar"] button[data-testid="baseButton-primary"],
        section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {
            background-color: #E8E7E3 !important;
            color: #2F2E2A !important;
            font-weight: 600 !important;
        }

        /* Nut bam trong vung noi dung chinh */
        .main .stButton > button {
            background-color: #FFFFFF;
            color: #37352F;
            border: 1px solid #E2E1DD;
            border-radius: 6px;
            font-weight: 500;
            font-size: 0.85rem;
            padding: 0.35rem 0.75rem;
            box-shadow: none !important;
        }
        .main .stButton > button:hover {
            background-color: #F5F5F3;
            border-color: #D3D1CB;
        }
        .main button[kind="primary"],
        .main button[data-testid="baseButton-primary"],
        .main button[data-testid="stBaseButton-primary"] {
            background-color: #2F6FDE !important;
            color: #FFFFFF !important;
            border-color: #2F6FDE !important;
        }
        .main button[kind="primary"]:hover,
        .main button[data-testid="baseButton-primary"]:hover,
        .main button[data-testid="stBaseButton-primary"]:hover {
            background-color: #255BC0 !important;
        }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            border: 1px solid #E9E9E7 !important;
            border-radius: 8px !important;
            background-color: #FFFFFF;
            padding: 0.7rem 0.9rem !important;
        }

        /* Breadcrumb & Tieu de trang */
        .notion-breadcrumb {
            font-size: 0.8rem;
            color: #9B9A97;
            margin-bottom: 0.45rem;
        }
        .notion-page-title {
            font-size: 1.95rem;
            font-weight: 700;
            color: #37352F;
            line-height: 1.25;
            margin: 0 0 0.25rem 0;
        }
        .notion-subtitle {
            font-size: 0.92rem;
            color: #787774;
            margin-bottom: 1.25rem;
        }
        .notion-section-title {
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #9B9A97;
            margin: 1rem 0 0.55rem 0;
        }
        .sidebar-group-label {
            font-size: 0.72rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #9B9A97;
            padding: 0.5rem 0.65rem 0.25rem 0.65rem;
        }

        /* Callout */
        .notion-callout {
            background-color: #F7F7F5;
            border: 1px solid #ECEBE7;
            border-radius: 8px;
            padding: 0.8rem 1rem;
            font-size: 0.9rem;
            color: #37352F;
            margin-bottom: 0.9rem;
        }
        .notion-callout-warn {
            background-color: #FBF3DB;
            border-color: #F2E2B1;
            color: #4A3714;
        }
        .notion-callout-muted {
            background-color: #FBFBFA;
            border: 1px dashed #E2E1DD;
            color: #787774;
            font-size: 0.88rem;
        }

        /* The Workspace gon sach (khong hien slug ky thuat) */
        .ws-card {
            background: #FFFFFF;
            border: 1px solid #E9E9E7;
            border-radius: 10px;
            padding: 1rem 1.1rem;
            height: 100%;
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }
        .ws-card:hover {
            border-color: #D3D1CB;
            box-shadow: 0 2px 8px rgba(15, 15, 15, 0.04);
        }
        .ws-card-header {
            display: flex;
            align-items: flex-start;
            gap: 0.5rem;
            font-size: 1rem;
            font-weight: 600;
            color: #37352F;
            margin-bottom: 0.45rem;
            min-height: 2.5rem;
            line-height: 1.35;
        }
        .ws-card-badge-row {
            margin-bottom: 0.8rem;
        }
        .ws-progress-label {
            display: flex;
            justify-content: space-between;
            font-size: 0.78rem;
            color: #787774;
            margin-bottom: 0.3rem;
        }
        .ws-progress-track {
            width: 100%;
            height: 5px;
            background: #EFEFED;
            border-radius: 99px;
            overflow: hidden;
            margin-bottom: 0.85rem;
        }
        .ws-progress-fill {
            height: 100%;
            background: #2F6FDE;
            border-radius: 99px;
        }
        .ws-card-stats {
            display: flex;
            justify-content: space-between;
            font-size: 0.82rem;
            color: #5C5A55;
            padding-top: 0.65rem;
            border-top: 1px solid #F1F1EF;
        }
        .ws-card-deadline {
            margin-top: 0.45rem;
            font-size: 0.78rem;
            color: #9B9A97;
        }

        /* Pill Tags pastel */
        .notion-tag {
            display: inline-block;
            padding: 2px 7px;
            border-radius: 4px;
            font-size: 0.73rem;
            font-weight: 500;
            margin-right: 4px;
            line-height: 1.35;
        }
        .tag-urgent   { background: #FFE2DD; color: #5D1715; }
        .tag-high     { background: #FADEC9; color: #49290E; }
        .tag-medium   { background: #FDECC8; color: #402C1B; }
        .tag-low      { background: #DBEDDB; color: #1C3829; }
        .tag-todo     { background: #E3E2E0; color: #32302C; }
        .tag-progress { background: #D3E5EF; color: #183347; }
        .tag-blocked  { background: #FFE2DD; color: #5D1715; }
        .tag-done     { background: #DBEDDB; color: #1C3829; }
        .tag-project  { background: #E8F0FE; color: #1E4D8C; }
        .tag-subject  { background: #F3E8FF; color: #5B2C83; }
        .tag-ws       { background: #F1F1EF; color: #5C5A55; }

        /* Kanban & Deadline list */
        .kanban-col-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.6rem;
            padding: 0.2rem 0.1rem;
        }
        .kanban-count {
            font-size: 0.78rem;
            color: #9B9A97;
            font-weight: 500;
        }
        .kanban-card-title {
            font-size: 0.88rem;
            font-weight: 600;
            color: #37352F;
            margin-bottom: 0.4rem;
            line-height: 1.35;
        }
        .kanban-card-meta {
            font-size: 0.76rem;
            color: #787774;
            margin-top: 0.35rem;
        }
        .deadline-item-title {
            font-size: 0.9rem;
            font-weight: 600;
            color: #37352F;
            line-height: 1.35;
        }
        .deadline-item-sub {
            font-size: 0.78rem;
            color: #787774;
            margin-top: 2px;
        }

        /* Khung doc ghi chu Markdown can doi hon */
        .note-reader h1 { font-size: 1.45rem !important; margin-top: 0.4rem; }
        .note-reader h2 { font-size: 1.18rem !important; margin-top: 0.9rem; }
        .note-reader h3 { font-size: 1.02rem !important; margin-top: 0.7rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(breadcrumb: str, title: str, subtitle: str = "") -> None:
    st.markdown(
        f'<div class="notion-breadcrumb">{html.escape(breadcrumb)}</div>'
        f'<div class="notion-page-title">{html.escape(title)}</div>'
        + (f'<div class="notion-subtitle">{html.escape(subtitle)}</div>' if subtitle else ""),
        unsafe_allow_html=True,
    )


def render_callout(text: str, variant: str = "default") -> None:
    cls = "notion-callout"
    if variant == "warn":
        cls += " notion-callout-warn"
    elif variant == "muted":
        cls += " notion-callout-muted"
    st.markdown(f'<div class="{cls}">{text}</div>', unsafe_allow_html=True)


def badge_html(label: str, css_class: str) -> str:
    return f'<span class="notion-tag {css_class}">{html.escape(label)}</span>'


def priority_badge_html(priority: str) -> str:
    label, css = PRIORITY_LABELS.get(priority, (priority, "tag-ws"))
    return badge_html(label, css)


def status_badge_html(status: str) -> str:
    label, css = STATUS_LABELS.get(status, (status, "tag-ws"))
    return badge_html(label, css)


def render_workspace_card(ws: dict[str, Any]) -> None:
    ws_id = ws.get("workspace_id") or ws.get("id") or "unknown"
    ws_name = ws.get("name") or ws_id
    ws_type = ws.get("type") or ws.get("workspace_type") or "workspace"
    default_icon = "📚" if ws_type == "subject" else "💻"
    icon = WORKSPACE_ICONS.get(ws_id, default_icon)

    type_badge = (
        badge_html("Môn học", "tag-subject")
        if ws_type == "subject"
        else badge_html("Đồ án", "tag-project")
    )

    progress = ws.get("progress_percent")
    pct = max(0, min(100, int(progress))) if progress is not None else 0
    progress_text = f"{pct}%" if progress is not None else "Chưa cập nhật"

    open_count = ws.get(
        "open_tasks",
        ws.get("pending_tasks", ws.get("todo_tasks", 0)),
    )
    overdue_count = ws.get("overdue_tasks", 0)
    nearest = ws.get("nearest_deadline") or ws.get("next_deadline") or "Không có"
    overdue_style = ' style="color:#C4554D;font-weight:600;"' if overdue_count else ""

    st.markdown(
        f"""
        <div class="ws-card">
            <div class="ws-card-header"><span>{icon}</span><span>{html.escape(str(ws_name))}</span></div>
            <div class="ws-card-badge-row">{type_badge}</div>
            <div class="ws-progress-label"><span>Tiến độ</span><span>{html.escape(progress_text)}</span></div>
            <div class="ws-progress-track"><div class="ws-progress-fill" style="width:{pct}%;"></div></div>
            <div class="ws-card-stats">
                <span>Đang mở: <b>{open_count}</b></span>
                <span{overdue_style}>Quá hạn: <b>{overdue_count}</b></span>
            </div>
            <div class="ws-card-deadline">Hạn gần nhất: <b>{html.escape(str(nearest))}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )