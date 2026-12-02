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

THEMES = {
    "dark": {
        "bg_main": "#191919",
        "bg_sidebar": "#202020",
        "bg_card": "#202020",
        "bg_card_hover": "#252525",
        "bg_input": "#262626",
        "bg_btn": "#252525",
        "bg_btn_hover": "#303030",
        "bg_nav_hover": "#2B2B2B",
        "bg_nav_active": "#2E2E2E",
        "bg_chat_user": "#262626",
        "bg_code": "#2D2D2D",
        "text_code": "#F28B82",
        "bg_callout": "#202020",
        "bg_callout_warn": "#2F281B",
        "border_callout_warn": "#4A3D24",
        "text_callout_warn": "#F2D7A0",
        "bg_callout_muted": "#1D1D1D",
        "border": "#2E2E2E",
        "border_hover": "#444444",
        "border_subtle": "#2A2A2A",
        "text_main": "#E3E3E3",
        "text_strong": "#F5F5F5",
        "text_muted": "#9B9A97",
        "text_faint": "#7A7A7A",
        "accent": "#2383E2",
        "accent_hover": "#1B6EC2",
        "track_bg": "#2E2E2E",
        "overdue": "#FF7B72",
        # Pill tags
        "tag_urgent_bg": "#522E2A", "tag_urgent_fg": "#FF9E99",
        "tag_high_bg": "#4C3422",   "tag_high_fg": "#FFA344",
        "tag_medium_bg": "#4A3F23", "tag_medium_fg": "#FFDC49",
        "tag_low_bg": "#243B2E",    "tag_low_fg": "#6FCF97",
        "tag_todo_bg": "#2F2F2F",   "tag_todo_fg": "#D4D4D4",
        "tag_prog_bg": "#1F344D",   "tag_prog_fg": "#6FB3F2",
        "tag_proj_bg": "#1F344D",   "tag_proj_fg": "#7CC0FF",
        "tag_subj_bg": "#362847",   "tag_subj_fg": "#CBA6F7",
        "tag_ws_bg": "#2B2B2B",     "tag_ws_fg": "#B8B8B8",
    },
    "light": {
        "bg_main": "#FFFFFF",
        "bg_sidebar": "#F7F7F5",
        "bg_card": "#FFFFFF",
        "bg_card_hover": "#FBFBFA",
        "bg_input": "#FFFFFF",
        "bg_btn": "#FFFFFF",
        "bg_btn_hover": "#F2F2F0",
        "bg_nav_hover": "#ECEBE7",
        "bg_nav_active": "#E6E5E1",
        "bg_chat_user": "#F3F3F1",
        "bg_code": "#F1F1EF",
        "text_code": "#EB5757",
        "bg_callout": "#F7F7F5",
        "bg_callout_warn": "#FBF3DB",
        "border_callout_warn": "#F2E2B1",
        "text_callout_warn": "#4A3714",
        "bg_callout_muted": "#FBFBFA",
        "border": "#E9E9E7",
        "border_hover": "#D3D1CB",
        "border_subtle": "#EFEFED",
        "text_main": "#37352F",
        "text_strong": "#1F1E1B",
        "text_muted": "#787774",
        "text_faint": "#9B9A97",
        "accent": "#2F6FDE",
        "accent_hover": "#255BC0",
        "track_bg": "#EFEFED",
        "overdue": "#C4554D",
        # Pill tags
        "tag_urgent_bg": "#FFE2DD", "tag_urgent_fg": "#5D1715",
        "tag_high_bg": "#FADEC9",   "tag_high_fg": "#49290E",
        "tag_medium_bg": "#FDECC8", "tag_medium_fg": "#402C1B",
        "tag_low_bg": "#DBEDDB",    "tag_low_fg": "#1C3829",
        "tag_todo_bg": "#E3E2E0",   "tag_todo_fg": "#32302C",
        "tag_prog_bg": "#D3E5EF",   "tag_prog_fg": "#183347",
        "tag_proj_bg": "#E8F0FE",   "tag_proj_fg": "#1E4D8C",
        "tag_subj_bg": "#F3E8FF",   "tag_subj_fg": "#5B2C83",
        "tag_ws_bg": "#F1F1EF",     "tag_ws_fg": "#5C5A55",
    },
}


def apply_notion_theme(theme_mode: str = "dark", font_mode: str = "mono") -> None:
    """Ap dung Notion Dark/Light dong bo toan bo mau chu, chat, input va font."""
    c = THEMES["light"] if theme_mode == "light" else THEMES["dark"]

    if font_mode == "mono":
        primary_font = "'IBM Plex Mono', 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace"
        ui_font = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    else:
        primary_font = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
        ui_font = primary_font

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Inter:wght@400;500;600;700&display=swap');

        /* 1. Nen chinh & Mau chu dong bo toan app */
        .stApp, [data-testid="stAppViewContainer"] {{
            background-color: {c['bg_main']} !important;
            color: {c['text_main']} !important;
            font-family: {primary_font} !important;
        }}
        .stApp p, .stApp li, .stApp label,
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li,
        [data-testid="stMarkdownContainer"] em {{
            color: {c['text_main']} !important;
            font-family: {primary_font} !important;
        }}
        .stApp h1, .stApp h2, .stApp h3, .stApp h4,
        [data-testid="stMarkdownContainer"] strong,
        [data-testid="stMarkdownContainer"] b {{
            color: {c['text_strong']} !important;
            font-family: {primary_font} !important;
        }}
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {{
            color: {c['text_muted']} !important;
        }}

        /* Inline code & code block khong choi trang */
        [data-testid="stMarkdownContainer"] code {{
            background-color: {c['bg_code']} !important;
            color: {c['text_code']} !important;
            padding: 0.12rem 0.35rem;
            border-radius: 4px;
            font-size: 0.86em;
        }}
        [data-testid="stCodeBlock"] pre {{
            background-color: {c['bg_card']} !important;
            color: {c['text_main']} !important;
            border: 1px solid {c['border']} !important;
        }}

        /* 2. An thanh trang tri, nut Deploy & Press Enter */
        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}
        [data-testid="stDecoration"],
        .stAppDeployButton,
        [data-testid="InputInstructions"] {{
            display: none !important;
        }}

        .block-container {{
            padding-top: 1.75rem;
            padding-bottom: 3rem;
            max-width: 1120px;
        }}

        /* 3. Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: {c['bg_sidebar']} !important;
            border-right: 1px solid {c['border']} !important;
        }}
        section[data-testid="stSidebar"] .block-container {{
            padding-top: 1.1rem;
        }}
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] button,
        section[data-testid="stSidebar"] input,
        section[data-testid="stSidebar"] label {{
            font-family: {ui_font} !important;
        }}
        .sidebar-brand-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {c['text_strong']};
        }}
        .sidebar-brand-sub {{
            font-size: 0.78rem;
            color: {c['text_faint']};
            margin-top: 2px;
        }}

        /* Nut dieu huong Sidebar */
        section[data-testid="stSidebar"] .stButton > button {{
            width: 100%;
            justify-content: flex-start !important;
            text-align: left !important;
            background-color: transparent !important;
            color: {c['text_muted']} !important;
            border: none !important;
            border-radius: 6px;
            padding: 0.42rem 0.65rem;
            font-size: 0.88rem;
            font-weight: 500;
            box-shadow: none !important;
            transition: background-color 0.12s ease, color 0.12s ease;
        }}
        section[data-testid="stSidebar"] .stButton > button p {{
            color: inherit !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover {{
            background-color: {c['bg_nav_hover']} !important;
            color: {c['text_strong']} !important;
        }}
        section[data-testid="stSidebar"] button[kind="primary"],
        section[data-testid="stSidebar"] button[data-testid="baseButton-primary"],
        section[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] {{
            background-color: {c['bg_nav_active']} !important;
            color: {c['text_strong']} !important;
            font-weight: 600 !important;
        }}

        /* 4. Inputs, Selectbox, Expander & Chat Bottom Bar */
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea {{
            background-color: {c['bg_input']} !important;
            color: {c['text_main']} !important;
            border: 1px solid {c['border']} !important;
            border-radius: 6px !important;
            font-family: {primary_font} !important;
        }}
        [data-testid="stTextInput"] input::placeholder,
        [data-testid="stTextArea"] textarea::placeholder {{
            color: {c['text_faint']} !important;
            opacity: 1 !important;
        }}
        [data-baseweb="select"] > div {{
            background-color: {c['bg_input']} !important;
            color: {c['text_main']} !important;
            border-color: {c['border']} !important;
        }}
        [data-baseweb="select"] span, [data-baseweb="select"] div {{
            color: {c['text_main']} !important;
        }}

        /* Expander khong bi chim chu */
        [data-testid="stExpander"] {{
            background-color: {c['bg_card']} !important;
            border: 1px solid {c['border']} !important;
            border-radius: 8px !important;
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p {{
            color: {c['text_main']} !important;
        }}

        /* Chat messages & Thanh nhap Chat o day (fix nen trang choi) */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"],
        .stChatFloatingInputContainer {{
            background-color: {c['bg_main']} !important;
            border-top: 1px solid {c['border_subtle']} !important;
        }}
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] > div {{
            background-color: {c['bg_input']} !important;
            border-color: {c['border']} !important;
        }}
        [data-testid="stChatInput"] textarea {{
            background-color: {c['bg_input']} !important;
            color: {c['text_main']} !important;
            caret-color: {c['text_strong']} !important;
        }}
        [data-testid="stChatInput"] textarea::placeholder {{
            color: {c['text_faint']} !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: transparent !important;
            border-radius: 8px;
        }}
        [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {{
            background-color: {c['bg_chat_user']} !important;
            border: 1px solid {c['border']} !important;
        }}

        /* 5. Nut bam trong vung noi dung chinh */
        .main .stButton > button {{
            background-color: {c['bg_btn']} !important;
            color: {c['text_main']} !important;
            border: 1px solid {c['border']} !important;
            border-radius: 6px;
            font-weight: 500;
            font-size: 0.84rem;
            padding: 0.35rem 0.75rem;
            box-shadow: none !important;
        }}
        .main .stButton > button p {{
            color: inherit !important;
        }}
        .main .stButton > button:hover {{
            background-color: {c['bg_btn_hover']} !important;
            border-color: {c['border_hover']} !important;
            color: {c['text_strong']} !important;
        }}
        .main button[kind="primary"],
        .main button[data-testid="baseButton-primary"],
        .main button[data-testid="stBaseButton-primary"] {{
            background-color: {c['accent']} !important;
            color: #FFFFFF !important;
            border-color: {c['accent']} !important;
        }}
        .main button[kind="primary"] p,
        .main button[data-testid="baseButton-primary"] p,
        .main button[data-testid="stBaseButton-primary"] p {{
            color: #FFFFFF !important;
        }}
        .main button[kind="primary"]:hover,
        .main button[data-testid="baseButton-primary"]:hover,
        .main button[data-testid="stBaseButton-primary"]:hover {{
            background-color: {c['accent_hover']} !important;
        }}

        /* Container border & Tabs */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border: 1px solid {c['border']} !important;
            border-radius: 8px !important;
            background-color: {c['bg_card']} !important;
            padding: 0.7rem 0.9rem !important;
        }}
        button[data-baseweb="tab"] {{
            color: {c['text_muted']} !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: {c['text_strong']} !important;
        }}
        hr {{
            border-color: {c['border']} !important;
        }}

        /* 6. Header, Breadcrumb & Callout */
        .notion-breadcrumb {{
            font-size: 0.78rem;
            color: {c['text_faint']};
            margin-bottom: 0.45rem;
        }}
        .notion-page-title {{
            font-size: 1.9rem;
            font-weight: 700;
            color: {c['text_strong']};
            line-height: 1.25;
            margin: 0 0 0.3rem 0;
            letter-spacing: -0.02em;
        }}
        .notion-subtitle {{
            font-size: 0.88rem;
            color: {c['text_muted']};
            margin-bottom: 1.25rem;
        }}
        .notion-section-title {{
            font-size: 0.76rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {c['text_faint']};
            margin: 1rem 0 0.55rem 0;
        }}
        .sidebar-group-label {{
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {c['text_faint']};
            padding: 0.55rem 0.65rem 0.25rem 0.65rem;
        }}

        .notion-callout {{
            background-color: {c['bg_callout']};
            border: 1px solid {c['border']};
            border-radius: 8px;
            padding: 0.8rem 1rem;
            font-size: 0.88rem;
            color: {c['text_main']};
            margin-bottom: 0.9rem;
        }}
        .notion-callout-warn {{
            background-color: {c['bg_callout_warn']};
            border-color: {c['border_callout_warn']};
            color: {c['text_callout_warn']};
        }}
        .notion-callout-muted {{
            background-color: {c['bg_callout_muted']};
            border: 1px dashed {c['border']};
            color: {c['text_muted']};
            font-size: 0.85rem;
        }}

        /* 7. The Workspace */
        .ws-card {{
            background: {c['bg_card']};
            border: 1px solid {c['border']};
            border-radius: 10px;
            padding: 1rem 1.1rem;
            height: 100%;
            transition: border-color 0.15s ease, background-color 0.15s ease;
        }}
        .ws-card:hover {{
            border-color: {c['border_hover']};
            background: {c['bg_card_hover']};
        }}
        .ws-card-header {{
            display: flex;
            align-items: flex-start;
            gap: 0.5rem;
            font-size: 0.98rem;
            font-weight: 600;
            color: {c['text_strong']};
            margin-bottom: 0.45rem;
            min-height: 2.5rem;
            line-height: 1.35;
        }}
        .ws-card-badge-row {{ margin-bottom: 0.8rem; }}
        .ws-progress-label {{
            display: flex;
            justify-content: space-between;
            font-size: 0.76rem;
            color: {c['text_muted']};
            margin-bottom: 0.3rem;
        }}
        .ws-progress-track {{
            width: 100%;
            height: 5px;
            background: {c['track_bg']};
            border-radius: 99px;
            overflow: hidden;
            margin-bottom: 0.85rem;
        }}
        .ws-progress-fill {{
            height: 100%;
            background: {c['accent']};
            border-radius: 99px;
        }}
        .ws-card-stats {{
            display: flex;
            justify-content: space-between;
            font-size: 0.8rem;
            color: {c['text_main']};
            padding-top: 0.65rem;
            border-top: 1px solid {c['border_subtle']};
        }}
        .ws-card-deadline {{
            margin-top: 0.45rem;
            font-size: 0.76rem;
            color: {c['text_muted']};
        }}
        .ws-overdue {{
            color: {c['overdue']};
            font-weight: 600;
        }}

        /* 8. Pill Tags */
        .notion-tag {{
            display: inline-block;
            padding: 2px 7px;
            border-radius: 4px;
            font-size: 0.72rem;
            font-weight: 500;
            margin-right: 4px;
            line-height: 1.35;
        }}
        .tag-urgent   {{ background: {c['tag_urgent_bg']}; color: {c['tag_urgent_fg']} !important; }}
        .tag-high     {{ background: {c['tag_high_bg']};   color: {c['tag_high_fg']} !important; }}
        .tag-medium   {{ background: {c['tag_medium_bg']}; color: {c['tag_medium_fg']} !important; }}
        .tag-low      {{ background: {c['tag_low_bg']};    color: {c['tag_low_fg']} !important; }}
        .tag-todo     {{ background: {c['tag_todo_bg']};   color: {c['tag_todo_fg']} !important; }}
        .tag-progress {{ background: {c['tag_prog_bg']};   color: {c['tag_prog_fg']} !important; }}
        .tag-blocked  {{ background: {c['tag_urgent_bg']}; color: {c['tag_urgent_fg']} !important; }}
        .tag-done     {{ background: {c['tag_low_bg']};    color: {c['tag_low_fg']} !important; }}
        .tag-project  {{ background: {c['tag_proj_bg']};   color: {c['tag_proj_fg']} !important; }}
        .tag-subject  {{ background: {c['tag_subj_bg']};   color: {c['tag_subj_fg']} !important; }}
        .tag-ws       {{ background: {c['tag_ws_bg']};     color: {c['tag_ws_fg']} !important; }}

        /* 9. Kanban & Deadline */
        .kanban-col-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.6rem;
            padding: 0.2rem 0.1rem;
        }}
        .kanban-count {{ font-size: 0.76rem; color: {c['text_muted']}; font-weight: 500; }}
        .kanban-card-title {{
            font-size: 0.86rem;
            font-weight: 600;
            color: {c['text_strong']};
            margin-bottom: 0.4rem;
            line-height: 1.35;
        }}
        .kanban-card-meta {{ font-size: 0.75rem; color: {c['text_muted']}; margin-top: 0.35rem; }}
        .deadline-item-title {{
            font-size: 0.88rem;
            font-weight: 600;
            color: {c['text_strong']};
            line-height: 1.35;
        }}
        .deadline-item-sub {{ font-size: 0.76rem; color: {c['text_muted']}; margin-top: 3px; }}

        .note-reader h1 {{ font-size: 1.4rem !important; margin-top: 0.4rem; color: {c['text_strong']} !important; }}
        .note-reader h2 {{ font-size: 1.15rem !important; margin-top: 0.9rem; color: {c['text_strong']} !important; }}
        .note-reader h3 {{ font-size: 1.0rem !important; margin-top: 0.7rem; color: {c['text_main']} !important; }}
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
    overdue_cls = ' class="ws-overdue"' if overdue_count else ""

    st.markdown(
        f"""
        <div class="ws-card">
            <div class="ws-card-header"><span>{icon}</span><span>{html.escape(str(ws_name))}</span></div>
            <div class="ws-card-badge-row">{type_badge}</div>
            <div class="ws-progress-label"><span>Tiến độ</span><span>{html.escape(progress_text)}</span></div>
            <div class="ws-progress-track"><div class="ws-progress-fill" style="width:{pct}%;"></div></div>
            <div class="ws-card-stats">
                <span>Đang mở: <b>{open_count}</b></span>
                <span{overdue_cls}>Quá hạn: <b>{overdue_count}</b></span>
            </div>
            <div class="ws-card-deadline">Hạn gần nhất: <b>{html.escape(str(nearest))}</b></div>
        </div>
        """,
        unsafe_allow_html=True,
    )