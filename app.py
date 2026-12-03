from __future__ import annotations

import html
import importlib
import inspect
import os
import threading
from datetime import datetime, timedelta

import streamlit as st

try:
    from streamlit_calendar import calendar as st_calendar
except ImportError:
    st_calendar = None

from src.config import (
    APP_LANGUAGE,
    APP_TZ,
    MODEL_FALLBACK_CHAIN,
    STUDENT_AGENT_MODEL,
    USER_NAME,
)
from src.db.migrate import run_migrations
from src.handoff import handoff_service
from src.services import (
    calendar_category_service,
    calendar_service,
    chat_service,
    gmail_service,
    memory_service,
    project_wiki_service,
    proposal_service,
    quick_note_service,
    search_service,
    subject_index_service,
    subject_service,
    task_service,
    workspace_admin_service,
    workspace_service,
)
from src.ui import i18n as _i18n_mod
from src.ui.agent_runner import AGENT_REGISTRY, WorkbenchAgentClient
from src.ui.styles import (
    apply_notion_theme,
    badge_html,
    render_callout,
    render_page_header,
)
from src.ui.task_helpers import update_task_from_ui

importlib.reload(_i18n_mod)
_t = _i18n_mod.t

st.set_page_config(
    page_title="Personal Student AI Workbench",
    page_icon="🎓",
    layout="wide",
)

if "ui_theme_mode" not in st.session_state:
    st.session_state["ui_theme_mode"] = "dark"
if "ui_font_mode" not in st.session_state:
    st.session_state["ui_font_mode"] = "mono"
if "ui_lang" not in st.session_state:
    st.session_state["ui_lang"] = APP_LANGUAGE


def tr(key: str) -> str:
    return _t(key, st.session_state["ui_lang"])


apply_notion_theme(
    theme_mode=st.session_state["ui_theme_mode"],
    font_mode=st.session_state["ui_font_mode"],
)
run_migrations()

LOCALIZED_STATUS_LABELS = {
    "vi": {"todo": "Cần làm", "in_progress": "Đang làm", "done": "Hoàn thành"},
    "en": {"todo": "To Do", "in_progress": "In Progress", "done": "Done"},
}

LOCALIZED_PRIORITY_LABELS = {
    "vi": {"urgent": "Khẩn cấp", "high": "Cao", "medium": "Trung bình", "low": "Thấp"},
    "en": {"urgent": "Urgent", "high": "High", "medium": "Medium", "low": "Low"},
}

MASTERY_LABELS = {
    "vi": {
        "not_started": "Chưa học",
        "learning": "Đang học",
        "practicing": "Đang luyện tập",
        "reviewed": "Đã ôn tập",
        "mastered": "Đã nắm vững",
    },
    "en": {
        "not_started": "Not started",
        "learning": "Learning",
        "practicing": "Practicing",
        "reviewed": "Reviewed",
        "mastered": "Mastered",
    },
}


def _status_badge(status_key: str, lang: str) -> str:
    colors = {
        "todo": ("rgba(155,154,151,0.18)", "#A8A7A3"),
        "in_progress": ("rgba(35,131,226,0.20)", "#529CCA"),
        "done": ("rgba(39,174,96,0.20)", "#4DAB9A"),
    }
    bg, fg = colors.get(status_key, ("rgba(155,154,151,0.18)", "#A8A7A3"))
    lbl = LOCALIZED_STATUS_LABELS.get(lang, LOCALIZED_STATUS_LABELS["en"]).get(status_key, status_key)
    return (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:4px;'
        f'font-size:0.74rem;font-weight:600;background:{bg};color:{fg};">{lbl}</span>'
    )


def _priority_badge(priority_key: str, lang: str) -> str:
    key = (priority_key or "medium").lower()
    colors = {
        "urgent": ("rgba(235,87,87,0.22)", "#FF7369"),
        "high": ("rgba(242,153,74,0.22)", "#FFA344"),
        "medium": ("rgba(242,201,76,0.18)", "#DFAB01"),
        "low": ("rgba(155,154,151,0.18)", "#9B9A97"),
    }
    bg, fg = colors.get(key, colors["medium"])
    lbl = LOCALIZED_PRIORITY_LABELS.get(lang, LOCALIZED_PRIORITY_LABELS["en"]).get(key, key)
    return (
        f'<span style="display:inline-block;padding:1px 7px;border-radius:4px;'
        f'font-size:0.72rem;font-weight:600;background:{bg};color:{fg};margin-right:4px;">{lbl}</span>'
    )


def _render_localized_workspace_card(ws: dict, lang: str, is_dark: bool) -> None:
    """Hien thi the Workspace dong bo VI/EN va co khoang tho tach biet voi nut Open details."""
    ws_type = ws.get("type", "project")
    icon = "📚" if ws_type == "subject" else "💻"
    type_lbl = (
        ("Môn học" if lang == "vi" else "Subject")
        if ws_type == "subject"
        else ("Dự án" if lang == "vi" else "Project")
    )
    type_bg = "rgba(155,81,224,0.22)" if ws_type == "subject" else "rgba(35,131,226,0.22)"
    type_fg = "#C084FC" if ws_type == "subject" else "#60A5FA"

    pct = ws.get("progress_percent")
    pct_int = int(pct) if pct is not None else 0
    pct_text = (
        f"{pct_int}%"
        if pct is not None
        else ("Chưa cập nhật" if lang == "vi" else "Not updated")
    )

    open_cnt = ws.get("open_tasks", ws.get("open_task_count", ws.get("active_tasks", 0)))
    overdue_cnt = ws.get("overdue_tasks", ws.get("overdue_task_count", 0))
    next_dl = ws.get("next_deadline") or ws.get("nearest_deadline")
    dl_text = str(next_dl)[:10] if next_dl else ("Không có" if lang == "vi" else "None")

    lbl_prog = "Tiến độ" if lang == "vi" else "Progress"
    lbl_open = "Đang mở" if lang == "vi" else "Open"
    lbl_over = "Quá hạn" if lang == "vi" else "Overdue"
    lbl_dl = "Hạn gần nhất" if lang == "vi" else "Next deadline"

    c_bg = "#202020" if is_dark else "#FFFFFF"
    c_border = "rgba(255,255,255,0.09)" if is_dark else "rgba(55,53,47,0.12)"
    c_title = "#EBEBEB" if is_dark else "#2F2E2A"
    c_muted = "#8E8D8A" if is_dark else "#787774"
    c_bar_bg = "rgba(255,255,255,0.08)" if is_dark else "rgba(55,53,47,0.08)"
    over_color = "#FF7369" if overdue_cnt else c_title

    st.markdown(
        f"""
        <div style="background:{c_bg};border:1px solid {c_border};border-radius:10px;
                    padding:0.95rem 1.05rem;margin-bottom:0.6rem;min-height:178px;
                    display:flex;flex-direction:column;justify-content:space-between;">
            <div>
                <div style="font-size:0.94rem;font-weight:600;color:{c_title};
                            line-height:1.35;margin-bottom:0.55rem;">
                    {icon}&nbsp; {html.escape(str(ws.get('name', '')))}
                </div>
                <span style="display:inline-block;padding:2px 8px;border-radius:5px;
                             font-size:0.72rem;font-weight:600;background:{type_bg};color:{type_fg};">
                    {type_lbl}
                </span>
            </div>
            <div style="margin-top:0.85rem;">
                <div style="display:flex;justify-content:space-between;font-size:0.74rem;
                            color:{c_muted};margin-bottom:0.3rem;">
                    <span>{lbl_prog}</span>
                    <span>{pct_text}</span>
                </div>
                <div style="height:4px;border-radius:99px;background:{c_bar_bg};overflow:hidden;margin-bottom:0.75rem;">
                    <div style="height:100%;width:{pct_int}%;background:#2383E2;border-radius:99px;"></div>
                </div>
                <div style="display:flex;justify-content:space-between;font-size:0.78rem;
                            color:{c_title};margin-bottom:0.28rem;">
                    <span><span style="color:{c_muted};">{lbl_open}:</span> <b>{open_cnt}</b></span>
                    <span><span style="color:{c_muted};">{lbl_over}:</span> <b style="color:{over_color};">{overdue_cnt}</b></span>
                </div>
                <div style="font-size:0.74rem;color:{c_muted};">
                    {lbl_dl}: <b style="color:{c_title};">{dl_text}</b>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _inject_custom_polish_css(is_dark: bool) -> None:
    """Tinh chinh khung nhap chat 1 lop, bo vien thua o caption, dialog, the goi y va the duyet."""
    if is_dark:
        bottom_bg = "#191919"
        inp_bg = "#202020"
        inp_border = "rgba(255,255,255,0.10)"
        inp_hover = "rgba(255,255,255,0.18)"
        card_bg = "#202020"
        card_hover = "#272727"
        card_border = "rgba(255,255,255,0.09)"
        txt_fg = "#E6E6E6"
        muted_fg = "#9B9A97"
        pill_bg = "rgba(255,255,255,0.06)"
        dlg_bg = "#202020"
        dlg_border = "rgba(255,255,255,0.12)"
        dlg_shadow = "0 16px 48px rgba(0,0,0,0.60)"
        dlg_btn_bg = "#2A2A2A"
        dlg_btn_hover = "#343434"
    else:
        bottom_bg = "#FFFFFF"
        inp_bg = "#FBFBFA"
        inp_border = "rgba(55,53,47,0.14)"
        inp_hover = "rgba(55,53,47,0.24)"
        card_bg = "#FBFBFA"
        card_hover = "#F2F1EE"
        card_border = "rgba(55,53,47,0.12)"
        txt_fg = "#2F2E2A"
        muted_fg = "#787774"
        pill_bg = "rgba(55,53,47,0.06)"
        dlg_bg = "#FFFFFF"
        dlg_border = "rgba(55,53,47,0.14)"
        dlg_shadow = "0 16px 40px rgba(15,15,15,0.14)"
        dlg_btn_bg = "#FBFBFA"
        dlg_btn_hover = "#F2F1EE"

    st.markdown(
        f"""
        <style>
        /* Loai bo vien khung thua tren st.caption */
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] > div {{
            border: none !important;
            background: transparent !important;
            box-shadow: none !important;
            padding-left: 0 !important;
            padding-right: 0 !important;
        }}

        /* 1. Khung nhap chat 1 lop duy nhat kieu Notion */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"] {{
            background: {bottom_bg} !important;
            border-top: none !important;
            box-shadow: none !important;
        }}
        [data-testid="stBottom"] {{
            padding-top: 0.25rem !important;
            padding-bottom: 0.9rem !important;
        }}
        [data-testid="stChatInput"] {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
        }}
        [data-testid="stChatInput"] > div {{
            background: {inp_bg} !important;
            border: 1px solid {inp_border} !important;
            border-radius: 12px !important;
            box-shadow: none !important;
            padding: 0.12rem 0.3rem !important;
            transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
        }}
        [data-testid="stChatInput"] > div:hover {{
            border-color: {inp_hover} !important;
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: #2383E2 !important;
            box-shadow: 0 0 0 2px rgba(35,131,226,0.16) !important;
        }}
        [data-testid="stChatInput"] [data-baseweb="textarea"],
        [data-testid="stChatInput"] [data-baseweb="base-input"],
        [data-testid="stChatInput"] textarea {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            outline: none !important;
            font-size: 0.9rem !important;
            line-height: 1.5 !important;
            color: {txt_fg} !important;
        }}
        [data-testid="stChatInputSubmitButton"] {{
            border-radius: 8px !important;
            background: #2383E2 !important;
            color: #FFFFFF !important;
            transition: opacity 0.15s ease !important;
        }}
        [data-testid="stChatInputSubmitButton"]:hover {{
            opacity: 0.88 !important;
        }}
        [data-testid="stChatInputSubmitButton"]:disabled {{
            background: transparent !important;
            color: {muted_fg} !important;
            opacity: 0.4 !important;
        }}

        /* 2. The goi y cau lenh nhanh */
        [class*="st-key-qp_"] button {{
            background: {card_bg} !important;
            border: 1px solid {card_border} !important;
            border-radius: 10px !important;
            padding: 0.78rem 0.92rem !important;
            height: auto !important;
            min-height: 76px !important;
            align-items: flex-start !important;
            justify-content: flex-start !important;
            text-align: left !important;
            transition: background 0.15s ease, border-color 0.15s ease, transform 0.12s ease !important;
        }}
        [class*="st-key-qp_"] button:hover {{
            background: {card_hover} !important;
            border-color: #2383E2 !important;
            transform: translateY(-1px) !important;
        }}
        [class*="st-key-qp_"] button p {{
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: unset !important;
            line-height: 1.48 !important;
            font-size: 0.84rem !important;
            font-weight: 500 !important;
            color: {txt_fg} !important;
            text-align: left !important;
        }}

        /* 3. Cua so noi st.dialog (Event Settings) dong bo Dark / Light Mode */
        [data-testid="stDialog"] [role="dialog"],
        [data-baseweb="modal"] [role="dialog"] {{
            background: {dlg_bg} !important;
            border: 1px solid {dlg_border} !important;
            border-radius: 14px !important;
            box-shadow: {dlg_shadow} !important;
            color: {txt_fg} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] h1,
        [data-testid="stDialog"] [role="dialog"] h2,
        [data-testid="stDialog"] [role="dialog"] h3,
        [data-testid="stDialog"] [role="dialog"] p,
        [data-testid="stDialog"] [role="dialog"] span,
        [data-testid="stDialog"] [role="dialog"] label,
        [data-baseweb="modal"] [role="dialog"] h1,
        [data-baseweb="modal"] [role="dialog"] h2,
        [data-baseweb="modal"] [role="dialog"] h3,
        [data-baseweb="modal"] [role="dialog"] p {{
            color: {txt_fg} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[aria-label="Close"],
        [data-baseweb="modal"] [role="dialog"] button[aria-label="Close"] {{
            color: {muted_fg} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[aria-label="Close"] svg,
        [data-baseweb="modal"] [role="dialog"] button[aria-label="Close"] svg {{
            fill: currentColor !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[aria-label="Close"]:hover,
        [data-baseweb="modal"] [role="dialog"] button[aria-label="Close"]:hover {{
            color: {txt_fg} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] hr,
        [data-baseweb="modal"] [role="dialog"] hr {{
            border-color: {dlg_border} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[kind="secondary"],
        [data-baseweb="modal"] [role="dialog"] button[kind="secondary"] {{
            background: {dlg_btn_bg} !important;
            border: 1px solid {dlg_border} !important;
            color: {txt_fg} !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[kind="secondary"]:hover,
        [data-baseweb="modal"] [role="dialog"] button[kind="secondary"]:hover {{
            background: {dlg_btn_hover} !important;
            border-color: #2383E2 !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[kind="primary"],
        [data-baseweb="modal"] [role="dialog"] button[kind="primary"] {{
            background: #2383E2 !important;
            border: 1px solid #2383E2 !important;
            color: #FFFFFF !important;
        }}
        [data-testid="stDialog"] [role="dialog"] button[kind="primary"] p,
        [data-baseweb="modal"] [role="dialog"] button[kind="primary"] p {{
            color: #FFFFFF !important;
        }}

        /* 4. The de xuat cho duyet 1 cham */
        .prop-card-wrap {{
            border-left: 3px solid var(--prop-accent, #2383E2);
            padding: 0.1rem 0 0.1rem 0.85rem;
        }}
        .prop-card-title {{
            font-size: 0.94rem;
            font-weight: 600;
            color: {txt_fg};
            line-height: 1.35;
            margin-bottom: 0.42rem;
        }}
        .prop-card-meta {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px;
            font-size: 0.76rem;
            color: {muted_fg};
        }}
        .prop-card-time {{
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 1px 7px;
            border-radius: 5px;
            background: {pill_bg};
            color: {txt_fg};
            font-size: 0.74rem;
        }}
        .prop-card-reason {{
            margin-top: 0.45rem;
            font-size: 0.8rem;
            color: {muted_fg};
            line-height: 1.45;
        }}
        .qp-header {{
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.05em;
            text-transform: uppercase;
            color: {muted_fg};
            margin: 0.25rem 0 0.65rem 0;
        }}
        .done-row-title {{
            font-size: 0.86rem;
            color: {muted_fg};
            text-decoration: line-through;
        }}
        .done-row-meta {{
            font-size: 0.74rem;
            color: {muted_fg};
            display: flex;
            align-items: center;
            gap: 6px;
            margin-top: 2px;
        }}
        .kanban-empty-slot {{
            font-size: 0.8rem;
            color: {muted_fg};
            opacity: 0.45;
            padding: 0.45rem 0.2rem;
        }}
        .qn-empty-text {{
            font-size: 0.78rem;
            color: {muted_fg};
            padding: 0.3rem 0.1rem 0.05rem 0.1rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


_inject_custom_polish_css(st.session_state["ui_theme_mode"] == "dark")

QUICK_PROMPTS = {
    "vi": {
        "student_agent": [
            ("🗓️", "Cho tôi xem khoảng giờ trống ngày mai"),
            ("📊", "Tổng quan các workspace và deadline tuần này"),
            ("✨", "Tạo workspace môn học 'Tiếng Anh học thuật'"),
        ],
        "subject_agent": [
            ("📚", "Liệt kê các tài liệu hiện có trong môn học"),
            ("📝", "Tóm tắt nội dung trọng tâm tài liệu mới nhất"),
            ("🎯", "Tạo 3 câu hỏi ôn tập từ tài liệu hiện có"),
        ],
    },
    "en": {
        "student_agent": [
            ("🗓️", "Show my free time slots tomorrow"),
            ("📊", "Overview of my workspaces and deadlines this week"),
            ("✨", "Create a subject workspace 'Academic Writing'"),
        ],
        "subject_agent": [
            ("📚", "List all available source documents in this subject"),
            ("📝", "Summarize the key concepts from the latest document"),
            ("🎯", "Create 3 practice questions from my study materials"),
        ],
    },
}


def _init_state() -> None:
    defaults = {
        "active_page": "overview",
        "agent_clients": {},
        "active_chat_sessions": {},
        "selected_chat_agent": "student_agent",
        "show_add_workspace": False,
        "selected_workspace_id": None,
        "ws_page_idx": 0,
        "pending_chat_prompt": None,
        "active_search_query": "",
        "uploader_nonce": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _get_client(agent_key: str) -> WorkbenchAgentClient:
    clients = st.session_state["agent_clients"]
    if agent_key not in clients:
        clients[agent_key] = WorkbenchAgentClient(agent_key)
    return clients[agent_key]


def _greeting_by_hour(hour: int) -> str:
    if hour < 12:
        return tr("greeting_morning")
    if hour < 18:
        return tr("greeting_afternoon")
    return tr("greeting_evening")


def _fmt_dt(val: str | None) -> str:
    if not val:
        return "—"
    raw = str(val).strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(APP_TZ)
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return raw.replace("T", " ")[:16]


def _fmt_date(val: str | None) -> str:
    if not val:
        return "—"
    raw = str(val).strip()
    return raw[:10] if len(raw) >= 10 else raw


def _safe_delete_task(workspace_id: str, task_id: int) -> None:
    """Xoa task an toan, tu dong truyen confirmed_by_user=True neu service yeu cau."""
    fn = getattr(task_service, "delete_task", None)
    if fn is None:
        raise RuntimeError("task_service.delete_task is not available.")
    params = inspect.signature(fn).parameters
    kwargs = {"confirmed_by_user": True} if "confirmed_by_user" in params else {}
    if "workspace_id" in params:
        fn(workspace_id=workspace_id, task_id=task_id, **kwargs)
    else:
        fn(task_id, **kwargs)


def _safe_delete_schedule_block(block_id: int) -> None:
    """Xoa block lich Workbench an toan."""
    fn = getattr(calendar_service, "delete_schedule_block", None)
    if fn is None:
        raise RuntimeError("calendar_service.delete_schedule_block is not available.")
    params = inspect.signature(fn).parameters
    kwargs = {"confirmed_by_user": True} if "confirmed_by_user" in params else {}
    if "block_id" in params:
        fn(block_id=block_id, **kwargs)
    else:
        fn(block_id, **kwargs)


def _render_deadline_rows(tasks: list[dict], ws_name_map: dict[str, str], prefix: str, lang: str) -> None:
    for t in tasks:
        with st.container(border=True):
            c_info, c_btn = st.columns([6, 1])
            ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
            c_info.markdown(
                f'<div class="deadline-item-title">#{t["id"]} {html.escape(str(t["title"]))}</div>'
                f'<div class="deadline-item-sub">'
                f'{_priority_badge(t.get("priority", "medium"), lang)}'
                f'{badge_html(ws_label, "tag-ws")}'
                f' &nbsp;·&nbsp; 📅 {_fmt_date(t.get("deadline"))}'
                f'</div>',
                unsafe_allow_html=True,
            )
            if c_btn.button(
                "✔️",
                key=f"{prefix}_done_{t['id']}",
                help=tr("mark_done_help"),
                use_container_width=True,
            ):
                task_service.complete_task(t["workspace_id"], t["id"])
                st.rerun()


def _render_pending_proposals(
    ws_name_map: dict[str, str],
    prefix: str,
    lang: str,
    session_id: str | None = None,
) -> None:
    """Hien thi cac the de xuat cho duyet 1 cham (M10.3) gon dep kieu Notion."""
    prop_fb = st.session_state.pop("prop_feedback", None)
    if prop_fb:
        fb_kind, fb_msg = prop_fb
        if fb_kind == "success":
            st.success(fb_msg)
        else:
            st.error(fb_msg)

    pending = proposal_service.list_pending_proposals(session_id=session_id)
    if not pending:
        return

    st.markdown(
        f'<div class="notion-section-title">{tr("prop_section_title")} ({len(pending)})</div>',
        unsafe_allow_html=True,
    )
    for item in pending:
        pid = item["id"]
        kind = item["kind"]
        pl = item["payload"]
        ws_label = ws_name_map.get(pl.get("workspace_id", ""), pl.get("workspace_id", ""))
        title_safe = html.escape(str(pl.get("title", "")))
        reason_raw = (item.get("reason") or "").strip()
        reason_html = (
            f'<div class="prop-card-reason">{html.escape(reason_raw)}</div>'
            if reason_raw
            else ""
        )

        if kind == "create_task":
            accent = "#2383E2"
            icon = "☑️"
            time_txt = f"📅 {_fmt_date(pl.get('deadline'))}"
            meta_html = (
                f'{badge_html(tr("prop_kind_task"), "tag-ws")}'
                f'{_priority_badge(pl.get("priority", "medium"), lang)}'
                f'{badge_html(ws_label, "tag-ws")}'
                f'<span class="prop-card-time">{time_txt}</span>'
            )
        else:
            accent = "#9B51E0"
            icon = "📅"
            time_txt = f"🕒 {_fmt_dt(pl.get('start_time'))} → {_fmt_dt(pl.get('end_time'))}"
            meta_html = (
                f'{badge_html(tr("prop_kind_cal"), "tag-ws")}'
                f'{badge_html(ws_label, "tag-ws")}'
                f'<span class="prop-card-time">{time_txt}</span>'
            )

        with st.container(border=True):
            c_info, c_ok, c_no = st.columns([4.8, 1.15, 0.52], vertical_alignment="center")
            c_info.markdown(
                f'<div class="prop-card-wrap" style="--prop-accent:{accent};">'
                f'<div class="prop-card-title">{icon} {title_safe}</div>'
                f'<div class="prop-card-meta">{meta_html}</div>'
                f'{reason_html}'
                f'</div>',
                unsafe_allow_html=True,
            )

            if c_ok.button(
                tr("prop_approve_btn"),
                key=f"{prefix}_ok_{pid}",
                type="primary",
                use_container_width=True,
            ):
                try:
                    proposal_service.approve_proposal(pid)
                    st.session_state["prop_feedback"] = (
                        "success",
                        f"{tr('prop_approved_ok')}: **{pl.get('title', '')}**",
                    )
                    st.rerun()
                except Exception as exc:
                    st.session_state["prop_feedback"] = ("error", str(exc))
                    st.rerun()

            if c_no.button(
                tr("prop_dismiss_btn"),
                key=f"{prefix}_no_{pid}",
                use_container_width=True,
            ):
                proposal_service.dismiss_proposal(pid)
                st.rerun()


@st.dialog("⚙️ Event Settings")
def _open_event_settings_dialog(ev: dict, categories: list[dict], lang: str) -> None:
    """Cua so noi kieu Notion khi bam vao su kien tren lich: doi mau 1 cham & xoa."""
    st.markdown(f"### {ev['title']}")
    st.markdown(
        f"<div style='font-size:0.82rem;opacity:0.78;margin-bottom:0.8rem;'>"
        f"🕒 {_fmt_dt(ev['start'])} → {_fmt_dt(ev['end'])}</div>",
        unsafe_allow_html=True,
    )

    color_lbl = "🎨 Chọn màu danh mục (1 chạm)" if lang == "vi" else "🎨 Color Category (1-click)"
    st.markdown(f"**{color_lbl}**")

    cur_cid = ev.get("category_id")
    ev_id = ev["id"]

    def _apply_cat(new_cid: int | None) -> None:
        try:
            if ev_id.startswith("wb_"):
                calendar_service.assign_category_to_schedule_block(int(ev_id[3:]), new_cid)
            elif ev_id.startswith("gc_"):
                calendar_service.assign_category_to_google_event(ev_id[3:], new_cid)
            st.session_state["cal_feedback"] = (
                "success",
                f"{tr('cal_color_updated')}: **{ev['title']}**",
            )
            st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

    all_choices: list[tuple[int | None, str, str]] = [
        (None, tr("cal_cat_none"), "#8E8D8A")
    ] + [(c["id"], c["name"], c["color_hex"]) for c in categories]

    for row_start in range(0, len(all_choices), 2):
        row_items = all_choices[row_start : row_start + 2]
        cols = st.columns(2, gap="small")
        for col, (cid, cname, chex) in zip(cols, row_items):
            is_cur = cid == cur_cid
            prefix_dot = "✓ " if is_cur else "● "
            if col.button(
                f"{prefix_dot}{cname}",
                key=f"dlg_cat_{ev_id}_{cid}",
                type="primary" if is_cur else "secondary",
                use_container_width=True,
            ):
                _apply_cat(cid)

    st.divider()

    if ev_id.startswith("wb_"):
        del_lbl = "🗑️ Xóa sự kiện này" if lang == "vi" else "🗑️ Delete this event"
        if st.button(del_lbl, key=f"dlg_del_{ev_id}", use_container_width=True):
            try:
                _safe_delete_schedule_block(int(ev_id[3:]))
                del_msg = "Đã xóa sự kiện" if lang == "vi" else "Deleted event"
                st.session_state["cal_feedback"] = ("success", f"{del_msg}: **{ev['title']}**")
                st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    else:
        g_note = (
            "Sự kiện từ Google Calendar — bạn có thể đổi màu hoặc kéo-thả giờ trực tiếp tại đây."
            if lang == "vi"
            else "Google Calendar event — recolor here or drag directly on the grid to reschedule."
        )
        st.markdown(f"<div style='font-size:0.78rem;opacity:0.7;'>{g_note}</div>", unsafe_allow_html=True)


_init_state()

now_dt = datetime.now(APP_TZ)
cal_status = calendar_service.get_calendar_connection_status()
gmail_status = gmail_service.get_gmail_connection_status()
inbox_files = handoff_service.list_inbox_files()
workspaces = workspace_service.list_workspaces()
ws_name_map = {w["id"]: w["name"] for w in workspaces}
quick_notes = quick_note_service.list_quick_notes(status="inbox")
cur_lang = st.session_state["ui_lang"]
is_dark = st.session_state["ui_theme_mode"] == "dark"

# ==============================================================================
# SIDEBAR: GLOBAL SEARCH + NAVIGATION + QUICK CAPTURE
# ==============================================================================
with st.sidebar:
    b_left, b_right = st.columns([3.8, 1])
    with b_left:
        st.markdown(
            f"""
            <div style="padding: 0.15rem 0.25rem 0.45rem 0.25rem;">
                <div class="sidebar-brand-title">🎓 AI Workbench</div>
                <div class="sidebar-brand-sub">{now_dt.strftime('%d/%m/%Y · %H:%M')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with b_right:
        if st.button(
            "☀️" if is_dark else "🌙",
            key="toggle_theme_btn",
            help=tr("toggle_theme_help"),
        ):
            st.session_state["ui_theme_mode"] = "light" if is_dark else "dark"
            st.rerun()

    # 1. GLOBAL SEARCH
    def _on_sidebar_search() -> None:
        q = st.session_state.get("sidebar_search_box", "").strip()
        if q:
            st.session_state["active_search_query"] = q
            st.session_state["active_page"] = "search"

    st.text_input(
        "Global Search",
        placeholder=tr("search_placeholder"),
        label_visibility="collapsed",
        key="sidebar_search_box",
        on_change=_on_sidebar_search,
    )

    inbox_suffix = f"  ({len(inbox_files)})" if inbox_files else ""
    nav_items = [
        ("overview", tr("nav_overview")),
        ("chat", tr("nav_chat")),
        ("tasks", f"{tr('nav_tasks')}{inbox_suffix}"),
        ("schedule", tr("nav_schedule")),
        ("subject", tr("nav_subject")),
        ("memory", tr("nav_memory")),
    ]
    st.markdown(f'<div class="sidebar-group-label">{tr("nav_group")}</div>', unsafe_allow_html=True)
    for page_key, label in nav_items:
        is_active = st.session_state["active_page"] == page_key
        if st.button(
            label,
            key=f"nav_{page_key}",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state["active_page"] = page_key
            if page_key == "overview":
                st.session_state["selected_workspace_id"] = None
            st.rerun()

    st.divider()

    # 2. QUICK CAPTURE
    base_qn_title = tr("quick_notes_title")
    qn_title = f"{base_qn_title} ({len(quick_notes)})" if quick_notes else base_qn_title
    with st.expander(qn_title, expanded=bool(quick_notes)):
        with st.form("quick_capture_form", clear_on_submit=True):
            new_note_text = st.text_input(
                "Quick Note:",
                placeholder=tr("quick_note_placeholder"),
                label_visibility="collapsed",
            )
            if st.form_submit_button(tr("quick_note_save"), use_container_width=True):
                if new_note_text.strip():
                    quick_note_service.add_quick_note(new_note_text.strip())
                    st.rerun()

        if quick_notes:
            for qn in quick_notes[:6]:
                nc1, nc2 = st.columns([4.5, 1])
                nc1.markdown(
                    f'<div class="qn-empty-text">• {html.escape(str(qn["content"]))}</div>',
                    unsafe_allow_html=True,
                )
                if nc2.button("✕", key=f"del_qn_{qn['id']}", help=tr("del_note_help")):
                    quick_note_service.delete_quick_note(qn["id"])
                    st.rerun()

            if st.button(
                tr("quick_note_triage"),
                key="triage_quick_notes_btn",
                use_container_width=True,
            ):
                lines = [
                    "Hãy phân loại các ghi chú nhanh (Quick Capture) sau vào đúng workspace "
                    "bằng cách đề xuất task phù hợp, sau đó gọi `mark_quick_note_processed_tool` "
                    "cho từng ghi chú đã xử lý xong:"
                ]
                for qn in quick_notes:
                    lines.append(f"- [Note #{qn['id']}] {qn['content']}")
                st.session_state["selected_chat_agent"] = "student_agent"
                st.session_state["pending_chat_prompt"] = "\n".join(lines)
                st.session_state["active_page"] = "chat"
                st.rerun()
        else:
            st.markdown(
                f'<div class="qn-empty-text">{html.escape(tr("quick_note_empty"))}</div>',
                unsafe_allow_html=True,
            )

    st.divider()

    cal_dot = tr("cal_ready") if cal_status["google_token_authorized"] else tr("cal_local")
    acc_cnt = gmail_status.get("account_count", 0)
    gmail_dot = (
        f"{tr('gmail_ready')} ({acc_cnt})"
        if gmail_status["gmail_token_authorized"]
        else tr("gmail_off")
    )
    st.markdown(
        f'<div style="font-size:0.76rem;opacity:0.8;padding:0.05rem 0.25rem 0.45rem 0.25rem;'
        f'display:flex;align-items:center;gap:8px;flex-wrap:wrap;">'
        f'<span>{cal_dot}</span><span>·</span><span>{gmail_dot}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    with st.expander(tr("settings_title"), expanded=False):
        s_bg = "rgba(255,255,255,0.03)" if is_dark else "rgba(55,53,47,0.035)"
        s_border = "rgba(255,255,255,0.08)" if is_dark else "rgba(55,53,47,0.10)"
        s_muted = "#8E8D8A" if is_dark else "#787774"
        s_text = "#D4D4D4" if is_dark else "#37352F"
        s_pill_bg = "rgba(255,255,255,0.08)" if is_dark else "rgba(55,53,47,0.08)"

        def _sec_lbl(text: str, top_margin: str = "0.2rem") -> None:
            st.markdown(
                f'<div style="font-size:0.68rem;font-weight:600;letter-spacing:0.06em;'
                f'text-transform:uppercase;color:{s_muted};margin:{top_margin} 0 0.35rem 0;">'
                f'{text}</div>',
                unsafe_allow_html=True,
            )

        # 1. Giao dien (Ngon ngu, Font & Focus Mode)
        _sec_lbl(tr("settings_sec_appearance"), top_margin="0.05rem")
        lang_choice = st.radio(
            tr("lang_label"),
            options=["vi", "en"],
            index=0 if st.session_state["ui_lang"] == "vi" else 1,
            format_func=lambda x: "Tiếng Việt" if x == "vi" else "English",
            horizontal=True,
            key="lang_mode_selector",
        )
        if lang_choice != st.session_state["ui_lang"]:
            st.session_state["ui_lang"] = lang_choice
            st.rerun()

        font_choice = st.radio(
            tr("font_label"),
            options=["mono", "sans"],
            index=0 if st.session_state["ui_font_mode"] == "mono" else 1,
            format_func=lambda x: "Mono" if x == "mono" else "Sans",
            horizontal=True,
            key="font_mode_selector",
        )
        if font_choice != st.session_state["ui_font_mode"]:
            st.session_state["ui_font_mode"] = font_choice
            st.rerun()

        cur_focus = memory_service.get_prefs().get("focus_mode", False)
        new_focus = st.toggle(
            tr("focus_mode_label"),
            value=cur_focus,
            help=tr("focus_mode_help"),
            key="focus_mode_toggle",
        )
        if new_focus != cur_focus:
            memory_service.set_focus_mode(new_focus)
            st.rerun()

        # 2. The thong so he thong gon 1 khoi kieu Notion
        _sec_lbl(tr("settings_sec_system"), top_margin="0.65rem")
        fallback_short = " → ".join(m.replace("gemini-", "") for m in MODEL_FALLBACK_CHAIN)
        student_short = STUDENT_AGENT_MODEL.replace("gemini-", "")
        st.markdown(
            f"""
            <div style="background:{s_bg};border:1px solid {s_border};border-radius:8px;
                        padding:0.55rem 0.65rem;font-size:0.74rem;line-height:1.65;color:{s_text};">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                    <span style="color:{s_muted};">Student</span>
                    <span style="background:{s_pill_bg};padding:1px 6px;border-radius:4px;font-size:0.7rem;">{student_short}</span>
                </div>
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;margin-top:4px;">
                    <span style="color:{s_muted};white-space:nowrap;">Subject</span>
                    <span style="background:{s_pill_bg};padding:1px 6px;border-radius:4px;font-size:0.68rem;text-align:right;">{fallback_short}</span>
                </div>
                <div style="display:flex;justify-content:space-between;margin-top:6px;padding-top:5px;border-top:1px solid {s_border};">
                    <span style="color:{s_muted};">Workspaces</span>
                    <span style="font-weight:600;">{len(workspaces)}</span>
                </div>
                <div style="display:flex;justify-content:space-between;">
                    <span style="color:{s_muted};">Handoff Inbox</span>
                    <span style="font-weight:600;">{len(inbox_files)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # 2.5. Google Calendar (Ket noi / Ngat ket noi 1 cham)
        _sec_lbl(tr("cal_settings_title"), top_margin="0.75rem")
        if cal_status["google_token_authorized"]:
            gc1, gc2 = st.columns([4.4, 1])
            gc1.markdown(
                f'<div style="background:{s_bg};border:1px solid {s_border};border-radius:6px;'
                f'padding:0.32rem 0.5rem;margin-bottom:0.25rem;line-height:1.3;">'
                f'<div style="font-size:0.74rem;font-weight:600;color:{s_text};">● {tr("cal_connected_label")}</div>'
                f'<div style="font-size:0.68rem;color:{s_muted};overflow:hidden;'
                f'text-overflow:ellipsis;white-space:nowrap;">{cal_status["calendar_id"]}</div></div>',
                unsafe_allow_html=True,
            )
            if gc2.button("✕", key="disc_gcal_btn", use_container_width=True):
                calendar_service.disconnect_google_calendar()
                st.rerun()
        elif cal_status["google_credentials_found"]:
            if st.button(tr("cal_connect_btn"), key="sidebar_connect_gcal", use_container_width=True):
                try:
                    calendar_service.connect_google_calendar()
                    st.success(tr("cal_connected_ok"))
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            st.markdown(
                f'<div style="font-size:0.71rem;color:{s_muted};line-height:1.35;">'
                f'{tr("cal_no_creds")}</div>',
                unsafe_allow_html=True,
            )

        # 3. Tai khoan Gmail (Da tai khoan)
        _sec_lbl(tr("gmail_accounts_title"), top_margin="0.75rem")
        connected_accs = gmail_status.get("accounts") or []
        if connected_accs:
            for acc in connected_accs:
                ga1, ga2 = st.columns([4.4, 1])
                email_sub = (
                    f'<div style="font-size:0.68rem;color:{s_muted};overflow:hidden;'
                    f'text-overflow:ellipsis;white-space:nowrap;">{acc["email"]}</div>'
                    if acc.get("email")
                    else ""
                )
                ga1.markdown(
                    f'<div style="background:{s_bg};border:1px solid {s_border};border-radius:6px;'
                    f'padding:0.32rem 0.5rem;margin-bottom:0.25rem;line-height:1.3;">'
                    f'<div style="font-size:0.74rem;font-weight:600;color:{s_text};">● {acc["label"]}</div>'
                    f'{email_sub}</div>',
                    unsafe_allow_html=True,
                )
                if ga2.button("✕", key=f"disc_gmail_{acc['id']}", use_container_width=True):
                    gmail_service.disconnect_gmail_account(acc["id"])
                    st.rerun()
        else:
            st.markdown(
                f'<div style="font-size:0.73rem;color:{s_muted};margin-bottom:0.35rem;">'
                f'{tr("gmail_none_connected")}</div>',
                unsafe_allow_html=True,
            )

        if gmail_status["google_credentials_found"]:
            new_g_label = st.text_input(
                "Gmail Label",
                placeholder=tr("gmail_acc_label_ph"),
                label_visibility="collapsed",
                key="new_gmail_acc_label",
            )
            if st.button(tr("gmail_add_btn"), key="btn_connect_more_gmail", use_container_width=True):
                try:
                    added = gmail_service.connect_gmail_account(new_g_label)
                    st.success(f"{tr('gmail_connected_ok')}: {added['label']} ({added.get('email', '')})")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
            st.markdown(
                f'<div style="font-size:0.69rem;color:{s_muted};line-height:1.35;margin-top:0.25rem;">'
                f'{tr("gmail_school_tip")}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<div style="font-size:0.71rem;color:{s_muted};line-height:1.35;">'
                f'{tr("gmail_no_creds")}</div>',
                unsafe_allow_html=True,
            )

        # 4. 2 nut he thong xep ngang gon gang
        st.markdown('<div style="height:0.55rem;"></div>', unsafe_allow_html=True)
        sys_c1, sys_c2 = st.columns(2, gap="small")
        with sys_c1:
            if st.button(tr("refresh_short"), key="sidebar_refresh", use_container_width=True):
                st.rerun()
        with sys_c2:
            if st.button(tr("shutdown_short"), key="sidebar_shutdown", use_container_width=True):
                st.warning(tr("shutdown_msg"))
                threading.Timer(0.6, os._exit, args=[0]).start()
                st.stop()

active_page = st.session_state["active_page"]

# ==============================================================================
# PAGE 0: KET QUA TIM KIEM TOAN CUC (GLOBAL SEARCH)
# ==============================================================================
if active_page == "search":
    query = st.session_state.get("active_search_query", "").strip()
    top_b1, _ = st.columns([1.4, 4])
    if top_b1.button(tr("back_overview"), use_container_width=True):
        st.session_state["active_page"] = "overview"
        st.rerun()

    render_page_header(
        breadcrumb="AI Workbench / Search",
        title=f"{tr('search_title')}: “{query}”" if query else tr("search_title"),
        subtitle=tr("search_sub"),
    )

    if not query:
        render_callout(tr("search_empty_hint"), variant="muted")
    else:
        res = search_service.global_search(query)
        total_hits = sum(len(v) for v in res.values())

        if total_hits == 0:
            render_callout(f"{tr('no_search_hits')} <b>{query}</b>.", variant="muted")
        else:
            st.caption(f"{tr('total_results')}: **{total_hits}**")

            if res["tasks"]:
                st.markdown('<div class="notion-section-title">✅ Tasks</div>', unsafe_allow_html=True)
                _render_deadline_rows(res["tasks"], ws_name_map, prefix="srch_t", lang=cur_lang)

            if res["confirmed_notes"]:
                st.markdown('<div class="notion-section-title">📚 Confirmed Notes</div>', unsafe_allow_html=True)
                for cn in res["confirmed_notes"]:
                    with st.container(border=True):
                        c1, c2 = st.columns([5, 1.3])
                        ws_label = ws_name_map.get(cn["workspace_id"], cn["workspace_id"])
                        c1.markdown(f"**📄 {cn['filename']}** · `{ws_label}`")
                        c1.caption(cn["snippet"])
                        if c2.button(
                            tr("open_detail"),
                            key=f"srch_cn_{cn['workspace_id']}_{cn['filename']}",
                            use_container_width=True,
                        ):
                            st.session_state["active_page"] = "subject"
                            st.rerun()

            if res["quick_notes"]:
                st.markdown('<div class="notion-section-title">📝 Quick Notes</div>', unsafe_allow_html=True)
                for qn in res["quick_notes"]:
                    with st.container(border=True):
                        st.markdown(f"**#{qn['id']}** ({qn['status']}) — {qn['content']}")
                        st.caption(_fmt_dt(qn.get("created_at")))

            if res["handoff"]:
                st.markdown('<div class="notion-section-title">📥 Handoff</div>', unsafe_allow_html=True)
                for hf in res["handoff"]:
                    with st.container(border=True):
                        ws_label = ws_name_map.get(hf["workspace_id"], hf["workspace_id"])
                        st.markdown(f"**{hf['report_id']}** · `{ws_label}` · {_fmt_dt(hf.get('created_at'))}")
                        st.caption(hf["snippet"])

# ==============================================================================
# PAGE 1: TONG QUAN (HOME + BRIEFING + PROPOSALS + CAROUSEL + PROJECT WIKI)
# ==============================================================================
elif active_page == "overview":
    selected_ws_id = st.session_state.get("selected_workspace_id")

    if selected_ws_id and selected_ws_id in ws_name_map:
        detail = workspace_admin_service.get_workspace_detail(selected_ws_id)
        ws_type = detail.get("type", "project")

        top_back, _ = st.columns([1.4, 4])
        if top_back.button(tr("back_overview"), use_container_width=True):
            st.session_state["selected_workspace_id"] = None
            st.rerun()

        type_txt = tr("type_subject") if ws_type == "subject" else tr("type_project")
        render_page_header(
            breadcrumb=f"AI Workbench / {detail['name']}",
            title=detail["name"],
            subtitle=f"ID: {detail['id']} · {type_txt}",
        )

        if ws_type == "project":
            ws_tab_info, ws_tab_wiki = st.tabs(["⚙️ Info & Tasks", "📖 Project Wiki & Handoff"])
        else:
            ws_tab_info = st.container()
            ws_tab_wiki = None

        with ws_tab_info:
            det_left, det_right = st.columns([1.15, 1], gap="medium")

            with det_left:
                with st.container(border=True):
                    st.markdown("**✏️ Edit Workspace**")
                    with st.form(f"edit_ws_form_{selected_ws_id}"):
                        e_name = st.text_input("Name", value=detail.get("name") or "")
                        e_desc = st.text_area(
                            "Description",
                            value=detail.get("description") or "",
                            height=80,
                        )
                        cur_pct = detail.get("progress_percent")
                        e_pct = st.slider(
                            "Progress (%)",
                            min_value=0,
                            max_value=100,
                            value=int(cur_pct) if cur_pct is not None else 0,
                        )
                        if ws_type == "subject":
                            ec1, ec2 = st.columns(2)
                            e_code = ec1.text_input("Course Code", value=detail.get("course_code") or "")
                            e_sem = ec2.text_input("Semester", value=detail.get("semester") or "")
                        else:
                            e_code, e_sem = None, None

                        if st.form_submit_button("💾 Save", type="primary"):
                            try:
                                workspace_admin_service.update_workspace_info(
                                    workspace_id=selected_ws_id,
                                    name=e_name,
                                    description=e_desc,
                                    progress_percent=e_pct,
                                    course_code=e_code,
                                    semester=e_sem,
                                )
                                st.success("Saved.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

                with st.expander("🗑️ Danger Zone", expanded=False):
                    confirm_del = st.checkbox(
                        f"Confirm delete '{detail['name']}'",
                        key=f"chk_del_{selected_ws_id}",
                    )
                    if st.button(
                        "Delete Workspace",
                        disabled=not confirm_del,
                        key=f"btn_del_{selected_ws_id}",
                    ):
                        workspace_admin_service.delete_workspace(selected_ws_id)
                        st.session_state["selected_workspace_id"] = None
                        st.session_state["ws_page_idx"] = 0
                        st.rerun()

            with det_right:
                st.markdown('<div class="notion-section-title">Open Tasks</div>', unsafe_allow_html=True)
                ws_tasks = [
                    t
                    for t in task_service.list_tasks(workspace_id=selected_ws_id)
                    if t.get("status") != "done"
                ]
                if ws_tasks:
                    _render_deadline_rows(ws_tasks, ws_name_map, prefix=f"det_{selected_ws_id}", lang=cur_lang)
                else:
                    render_callout("No open tasks.", variant="muted")

                if ws_type == "subject":
                    st.write("")
                    if st.button(tr("nav_subject"), use_container_width=True):
                        st.session_state["active_page"] = "subject"
                        st.rerun()

        if ws_tab_wiki is not None:
            with ws_tab_wiki:
                insights = project_wiki_service.get_latest_handoff_insights(selected_ws_id)
                st.markdown('<div class="notion-section-title">Latest Handoff</div>', unsafe_allow_html=True)
                if insights["has_data"]:
                    if insights["summary"]:
                        render_callout(
                            f"<b>{_fmt_dt(insights['updated_at'])}:</b> {insights['summary']}"
                        )
                    ic1, ic2 = st.columns(2, gap="medium")
                    with ic1:
                        with st.container(border=True):
                            st.markdown("**🚧 Blockers**")
                            if insights["blockers"]:
                                for b in insights["blockers"]:
                                    st.markdown(f"- {b}")
                            else:
                                st.caption("None.")
                    with ic2:
                        with st.container(border=True):
                            st.markdown("**🧭 Decisions**")
                            if insights["decisions"]:
                                for d in insights["decisions"]:
                                    st.markdown(f"- {d}")
                            else:
                                st.caption("None.")
                else:
                    render_callout("No handoff report found for this project yet.", variant="muted")

                st.markdown('<div class="notion-section-title">PROJECT_CONTEXT.md</div>', unsafe_allow_html=True)
                wiki_ctx = project_wiki_service.read_project_context(selected_ws_id)

                with st.expander(
                    f"📁 Path: {wiki_ctx['root_path'] or 'Not set'}",
                    expanded=not bool(wiki_ctx["root_path"]),
                ):
                    with st.form(f"set_root_path_{selected_ws_id}"):
                        new_root = st.text_input(
                            "Project directory path:",
                            value=wiki_ctx["root_path"],
                        )
                        if st.form_submit_button("Save Path"):
                            try:
                                project_wiki_service.save_project_root_path(selected_ws_id, new_root)
                                st.success("Path saved.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

                if wiki_ctx["root_path"]:
                    if wiki_ctx["message"]:
                        render_callout(wiki_ctx["message"], variant="muted")

                    wiki_mode = st.radio(
                        "View mode:",
                        options=["👁️ Read", "✏️ Edit"],
                        horizontal=True,
                        key=f"wiki_mode_{selected_ws_id}",
                    )

                    if wiki_mode == "👁️ Read":
                        if wiki_ctx["content"].strip():
                            with st.container(border=True):
                                st.markdown('<div class="note-reader">', unsafe_allow_html=True)
                                st.markdown(wiki_ctx["content"])
                                st.markdown("</div>", unsafe_allow_html=True)
                        else:
                            render_callout("PROJECT_CONTEXT.md is empty.", variant="muted")
                    else:
                        edited_md = st.text_area(
                            "PROJECT_CONTEXT.md:",
                            value=wiki_ctx["content"],
                            height=380,
                            key=f"wiki_editor_{selected_ws_id}",
                        )
                        if st.button("💾 Save PROJECT_CONTEXT.md", type="primary", key=f"save_wiki_{selected_ws_id}"):
                            try:
                                saved_path = project_wiki_service.save_project_context(selected_ws_id, edited_md)
                                st.success(f"Saved to `{saved_path}`.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

    else:
        st.session_state["selected_workspace_id"] = None
        render_page_header(
            breadcrumb="AI Workbench",
            title=f"{_greeting_by_hour(now_dt.hour)}, {USER_NAME}",
            subtitle=tr("overview_sub"),
        )

        # Thanh hanh dong nhanh AI Agent (Morning Briefing & Gmail Triage)
        act_c1, act_c2, _ = st.columns([1.25, 1.15, 3.6])
        with act_c1:
            if st.button(
                tr("briefing_btn"),
                key="btn_daily_briefing",
                help=tr("briefing_help"),
                use_container_width=True,
            ):
                today_iso = now_dt.strftime("%Y-%m-%d")
                if cur_lang == "vi":
                    brief_prompt = (
                        f"Hãy tạo Bản tin nhanh hôm nay ({today_iso}) thật ngắn gọn (tối đa 5–7 gạch đầu dòng): "
                        "1) Lịch hôm nay (kiểm tra cả Google Calendar nếu có), "
                        "2) Công việc quá hạn và deadline trong 3 ngày tới, "
                        "3) Các email thực sự quan trọng trong hộp thư Chính 48 giờ qua (nếu Gmail đã kết nối, tự bỏ qua quảng cáo/thông báo rác). "
                        "Nếu phát hiện deadline hoặc lịch hẹn mới từ email, hãy gọi `propose_task_tool` hoặc `propose_schedule_block_tool` để đẩy thành thẻ chờ tôi bấm duyệt 1 chạm."
                    )
                else:
                    brief_prompt = (
                        f"Generate a concise Daily Briefing for today ({today_iso}) in 5–7 bullet points: "
                        "1) Today's schedule (including Google Calendar if connected), "
                        "2) Overdue tasks and deadlines due within 3 days, "
                        "3) Important emails from the Primary inbox over the last 48 hours (if Gmail is connected; skip ads/noise). "
                        "If any email contains a new deadline or event, call `propose_task_tool` or `propose_schedule_block_tool` so I can approve them in 1 click."
                    )
                st.session_state["selected_chat_agent"] = "student_agent"
                st.session_state["pending_chat_prompt"] = brief_prompt
                st.session_state["active_page"] = "chat"
                st.rerun()

        with act_c2:
            gmail_ok = bool(gmail_status["gmail_token_authorized"])
            if st.button(
                tr("gmail_triage_btn"),
                key="btn_gmail_triage",
                disabled=not gmail_ok,
                help=tr("gmail_triage_help") if gmail_ok else tr("gmail_need_auth_help"),
                use_container_width=True,
            ):
                if cur_lang == "vi":
                    triage_prompt = (
                        "Hãy kiểm tra hộp thư Chính Gmail trong 48 giờ qua, tự lọc bỏ quảng cáo/thông báo rác, "
                        "đọc chi tiết những email quan trọng và phân loại thành: Cần hành động gấp, Deadline/Lịch hẹn, và Thông tin đáng chú ý. "
                        "Với mỗi hạn chót hoặc lịch mới phát hiện, hãy gọi `propose_task_tool` hoặc `propose_schedule_block_tool` để tạo thẻ chờ tôi duyệt 1 chạm."
                    )
                else:
                    triage_prompt = (
                        "Triage my Primary Gmail inbox from the last 48 hours. Ignore promotional/automated noise, "
                        "read full details of important messages, and group them into: Urgent / Action Required, Deadlines & Events, and Worth Knowing. "
                        "For each new deadline or event found, call `propose_task_tool` or `propose_schedule_block_tool` to queue 1-click approval cards."
                    )
                st.session_state["selected_chat_agent"] = "student_agent"
                st.session_state["pending_chat_prompt"] = triage_prompt
                st.session_state["active_page"] = "chat"
                st.rerun()

        # The de xuat cho duyet 1 cham
        _render_pending_proposals(ws_name_map, prefix="ov_prop", lang=cur_lang)

        if inbox_files:
            render_callout(
                f"📥 <b>{len(inbox_files)}</b> Handoff report(s) waiting in inbox.",
                variant="warn",
            )

        overview = workspace_service.get_all_workspaces_overview()
        page_size = 3
        total_pages = max(1, (len(overview) + page_size - 1) // page_size)
        cur_page = min(st.session_state["ws_page_idx"], total_pages - 1)
        st.session_state["ws_page_idx"] = cur_page

        if total_pages > 1:
            h1, h_prev, h_pg, h_next, h_add = st.columns([3.2, 0.45, 0.6, 0.45, 1.35])
            with h1:
                st.markdown(f'<div class="notion-section-title">{tr("workspaces_title")}</div>', unsafe_allow_html=True)
            with h_prev:
                if st.button("◀", key="ws_prev", disabled=(cur_page == 0), use_container_width=True):
                    st.session_state["ws_page_idx"] = max(0, cur_page - 1)
                    st.rerun()
            with h_pg:
                st.markdown(
                    f'<div style="text-align:center;font-size:0.82rem;color:#787774;padding-top:0.45rem;">'
                    f'{cur_page + 1}/{total_pages}</div>',
                    unsafe_allow_html=True,
                )
            with h_next:
                if st.button("▶", key="ws_next", disabled=(cur_page >= total_pages - 1), use_container_width=True):
                    st.session_state["ws_page_idx"] = min(total_pages - 1, cur_page + 1)
                    st.rerun()
            with h_add:
                btn_label = tr("close_btn") if st.session_state["show_add_workspace"] else tr("add_ws_btn")
                if st.button(btn_label, key="toggle_add_ws", use_container_width=True):
                    st.session_state["show_add_workspace"] = not st.session_state["show_add_workspace"]
                    st.rerun()
        else:
            ws_head_left, ws_head_right = st.columns([4, 1.35])
            with ws_head_left:
                st.markdown(f'<div class="notion-section-title">{tr("workspaces_title")}</div>', unsafe_allow_html=True)
            with ws_head_right:
                btn_label = tr("close_btn") if st.session_state["show_add_workspace"] else tr("add_ws_btn")
                if st.button(btn_label, key="toggle_add_ws", use_container_width=True):
                    st.session_state["show_add_workspace"] = not st.session_state["show_add_workspace"]
                    st.rerun()

        if st.session_state["show_add_workspace"]:
            with st.container(border=True):
                st.markdown(f"**{tr('add_ws_btn')}**")
                with st.form("create_workspace_form", clear_on_submit=True):
                    wc1, wc2 = st.columns([2, 1])
                    new_ws_name = wc1.text_input("Name *", placeholder="e.g. Academic Writing")
                    new_ws_type = wc2.selectbox(
                        "Type",
                        options=["subject", "project"],
                        format_func=lambda x: f"📚 {tr('type_subject')}" if x == "subject" else f"💻 {tr('type_project')}",
                    )
                    wc3, wc4 = st.columns(2)
                    new_course_code = wc3.text_input("Course Code", placeholder="e.g. ENG101")
                    new_semester = wc4.text_input("Semester", placeholder="e.g. Fall 2026")

                    preview_id = (
                        workspace_admin_service.slugify_workspace_id(new_ws_name, new_ws_type)
                        if new_ws_name.strip()
                        else ""
                    )
                    if preview_id:
                        st.caption(f"ID: `{preview_id}`")

                    sub_c1, _ = st.columns([1.2, 4])
                    if sub_c1.form_submit_button("Create", type="primary", use_container_width=True):
                        try:
                            created = workspace_admin_service.create_workspace(
                                name=new_ws_name,
                                ws_type=new_ws_type,
                                course_code=new_course_code,
                                semester=new_semester,
                            )
                            st.session_state["show_add_workspace"] = False
                            st.success(f"Created `{created['name']}`.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

        start_idx = cur_page * page_size
        visible_ws = overview[start_idx : start_idx + page_size]
        cols = st.columns(3, gap="medium")
        for col, ws in zip(cols, visible_ws):
            ws_id = ws.get("workspace_id") or ws.get("id")
            with col:
                _render_localized_workspace_card(ws, lang=cur_lang, is_dark=is_dark)
                if st.button(tr("open_detail"), key=f"open_ws_{ws_id}", use_container_width=True):
                    st.session_state["selected_workspace_id"] = ws_id
                    st.rerun()

        st.markdown(f'<div class="notion-section-title">{tr("weekly_priority")}</div>', unsafe_allow_html=True)
        c_left, c_right = st.columns(2, gap="medium")

        with c_left:
            st.markdown(f"**{tr('upcoming_7d')}**")
            upcoming = task_service.get_upcoming_tasks(days=7)
            if upcoming:
                _render_deadline_rows(upcoming, ws_name_map, prefix="up", lang=cur_lang)
            else:
                render_callout(tr("no_upcoming"), variant="muted")

        with c_right:
            st.markdown(f"**{tr('overdue_tasks')}**")
            overdue = task_service.get_overdue_tasks()
            if overdue:
                _render_deadline_rows(overdue, ws_name_map, prefix="ov", lang=cur_lang)
            else:
                render_callout(tr("no_overdue"), variant="muted")

# ==============================================================================
# PAGE 2: CHAT AI AGENTS (LUU LICH SU SQLITE + GOI Y NHANH + PROPOSALS)
# ==============================================================================
elif active_page == "chat":
    render_page_header(
        breadcrumb="AI Workbench / Chat",
        title=tr("chat_title"),
        subtitle=tr("chat_sub"),
    )

    selected_agent = st.selectbox(
        "Agent:",
        options=list(AGENT_REGISTRY.keys()),
        format_func=lambda k: tr(f"agent_{k}_label"),
        label_visibility="collapsed",
        key="selected_chat_agent",
    )

    sessions = chat_service.list_chat_sessions(selected_agent)
    if not sessions:
        created_s = chat_service.create_chat_session(selected_agent)
        sessions = chat_service.list_chat_sessions(selected_agent)
        st.session_state["active_chat_sessions"][selected_agent] = created_s["id"]

    session_ids = [s["id"] for s in sessions]
    current_sid = st.session_state["active_chat_sessions"].get(selected_agent)
    if current_sid not in session_ids:
        current_sid = session_ids[0]
        st.session_state["active_chat_sessions"][selected_agent] = current_sid

    session_map = {s["id"]: s for s in sessions}

    s_col1, s_col2, s_col3 = st.columns([3.5, 1.1, 0.9])
    with s_col1:
        def _fmt_session_title(title: str) -> str:
            if title in ("Phiên chat mới", "New Chat"):
                return tr("default_chat_title")
            return title

        picked_sid = st.selectbox(
            "Sessions:",
            options=session_ids,
            index=session_ids.index(current_sid),
            format_func=lambda sid: (
                f"{_fmt_session_title(session_map[sid]['title'])}  "
                f"({_fmt_dt(session_map[sid]['updated_at'])[5:]})"
            ),
            label_visibility="collapsed",
            key=f"chat_session_picker_{selected_agent}",
        )
        if picked_sid != current_sid:
            st.session_state["active_chat_sessions"][selected_agent] = picked_sid
            st.rerun()

    with s_col2:
        if st.button(tr("new_session"), key=f"new_chat_{selected_agent}", use_container_width=True):
            new_s = chat_service.create_chat_session(selected_agent)
            st.session_state["active_chat_sessions"][selected_agent] = new_s["id"]
            st.rerun()

    with s_col3:
        if st.button(tr("del_session"), key=f"del_chat_{selected_agent}", use_container_width=True):
            proposal_service.delete_proposals_for_session(current_sid)
            chat_service.delete_chat_session(current_sid)
            st.session_state["active_chat_sessions"].pop(selected_agent, None)
            st.rerun()

    st.divider()

    messages = chat_service.get_chat_messages(current_sid)
    prompts_list = QUICK_PROMPTS[cur_lang][selected_agent]

    if not messages:
        st.markdown(f'<div class="qp-header">{tr("quick_prompts_hint")}</div>', unsafe_allow_html=True)
        q_cols = st.columns(len(prompts_list), gap="small")
        for idx, (q_col, (q_icon, q_text)) in enumerate(zip(q_cols, prompts_list)):
            if q_col.button(f"{q_icon}  {q_text}", key=f"qp_{selected_agent}_{idx}", use_container_width=True):
                st.session_state["pending_chat_prompt"] = q_text
                st.rerun()

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            tools_used = msg.get("tools_used") or []
            if tools_used:
                with st.expander(f"🛠️ {len(tools_used)} tools", expanded=False):
                    st.code(", ".join(tools_used), language="text")

    # Chi hien thi the de xuat thuoc phien chat hien tai
    _render_pending_proposals(ws_name_map, prefix="chat_prop", lang=cur_lang, session_id=current_sid)

    typed_prompt = st.chat_input(f"{tr('chat_placeholder')} {selected_agent}...")
    pending_prompt = st.session_state.pop("pending_chat_prompt", None)
    active_prompt = typed_prompt or pending_prompt

    if active_prompt:
        prior_msgs = list(messages)
        chat_service.append_chat_message(current_sid, "user", active_prompt)

        with st.chat_message("user"):
            st.markdown(active_prompt)

        with st.chat_message("assistant"):
            with st.spinner(tr("thinking")):
                proposal_service.set_active_session_id(current_sid)
                try:
                    client = _get_client(selected_agent)
                    result = client.send_message(
                        session_id=current_sid,
                        user_text=memory_service.inject_context_into_prompt(active_prompt, lang=cur_lang),
                        prior_messages=prior_msgs,
                    )
                    reply = result["reply"]
                    tools_used = result["tools_used"]
                except Exception as exc:
                    reply = f"⚠️ Error: `{exc}`"
                    tools_used = []
                finally:
                    proposal_service.set_active_session_id(None)

            chat_service.append_chat_message(
                current_sid,
                "assistant",
                reply,
                tools_used=tools_used,
            )

        st.rerun()

# ==============================================================================
# PAGE 3: CONG VIEC (KANBAN 2 COT ACTIVE + ARCHIVE HOAN THANH + TABLE) & HANDOFF
# ==============================================================================
elif active_page == "tasks":
    render_page_header(
        breadcrumb="AI Workbench / Tasks",
        title=tr("tasks_title"),
        subtitle=tr("tasks_sub"),
    )

    with st.expander(
        f"📥 Handoff Inbox ({len(inbox_files)})",
        expanded=bool(inbox_files),
    ):
        if not inbox_files:
            st.caption("No `.json` files in `data/handoff/inbox/`.")
        else:
            for fname in inbox_files:
                f_col1, f_col2 = st.columns([4, 1])
                f_col1.code(fname)
                if f_col2.button(
                    "Import",
                    key=f"imp_{fname}",
                    type="primary",
                    use_container_width=True,
                ):
                    try:
                        res = handoff_service.import_project_update_file(fname)
                        st.success(
                            f"Imported `{res['report_id']}` ({res['progress_percent']}%, "
                            f"+{len(res['created_tasks'])} tasks)."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Rejected `{fname}`: {exc}")

    with st.expander(tr("add_task_exp"), expanded=False):
        with st.form("quick_add_task_form", clear_on_submit=True):
            qc1, qc2 = st.columns([2, 1])
            new_title = qc1.text_input("Title", placeholder="e.g. Write midterm report")
            new_ws = qc2.selectbox(
                "Workspace",
                options=[w["id"] for w in workspaces],
                format_func=lambda wid: ws_name_map.get(wid, wid),
            )
            qc3, qc4, qc5 = st.columns([1, 1, 1])
            new_priority = qc3.selectbox("Priority", ["medium", "high", "urgent", "low"])
            new_deadline = qc4.text_input("Deadline (YYYY-MM-DD)", placeholder="2026-12-10")
            qc5.write("")
            qc5.write("")
            submitted = qc5.form_submit_button("Add", type="primary", use_container_width=True)

            if submitted:
                if not new_title.strip():
                    st.warning("Title is required.")
                else:
                    try:
                        task_service.create_task(
                            workspace_id=new_ws,
                            title=new_title.strip(),
                            priority=new_priority,
                            deadline=new_deadline.strip() or None,
                        )
                        st.success("Task created.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 2])
    ws_filter = ctrl1.selectbox(
        "Workspace:",
        ["(All)"] + [w["id"] for w in workspaces],
        format_func=lambda wid: "(All)" if wid == "(All)" else ws_name_map.get(wid, wid),
    )
    priority_filter = ctrl2.selectbox("Priority:", ["(All)", "urgent", "high", "medium", "low"])
    view_mode = ctrl3.radio(
        "View:",
        options=["🗂️ Kanban", "📋 Table"],
        horizontal=True,
    )

    all_tasks = task_service.list_tasks(
        workspace_id=None if ws_filter == "(All)" else ws_filter,
        status=None,
    )
    if priority_filter != "(All)":
        all_tasks = [t for t in all_tasks if t.get("priority") == priority_filter]

    active_tasks = [t for t in all_tasks if t.get("status") != "done"]
    done_tasks = [t for t in all_tasks if t.get("status") == "done"]

    st.write("")

    if not all_tasks:
        render_callout("No tasks yet.", variant="muted")

    elif view_mode == "🗂️ Kanban":
        statuses = ["todo", "in_progress"]
        k_cols = st.columns(2, gap="medium")

        for col, st_key in zip(k_cols, statuses):
            if st_key == "todo":
                col_tasks = [t for t in active_tasks if t.get("status") not in ("in_progress", "done")]
            else:
                col_tasks = [t for t in active_tasks if t.get("status") == "in_progress"]

            with col:
                st.markdown(
                    f'<div class="kanban-col-header">'
                    f'{_status_badge(st_key, cur_lang)}'
                    f'<span class="kanban-count">{len(col_tasks)}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if not col_tasks:
                    st.markdown('<div class="kanban-empty-slot">—</div>', unsafe_allow_html=True)
                for t in col_tasks:
                    with st.container(border=True):
                        ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
                        st.markdown(
                            f'<div class="kanban-card-title">#{t["id"]} {html.escape(str(t["title"]))}</div>'
                            f'<div>{_priority_badge(t.get("priority", "medium"), cur_lang)}'
                            f'{badge_html(ws_label, "tag-ws")}</div>'
                            f'<div class="kanban-card-meta">📅 {_fmt_date(t.get("deadline"))}</div>',
                            unsafe_allow_html=True,
                        )
                        st.write("")
                        if st_key == "todo":
                            b1, b2 = st.columns(2)
                            if b1.button("▶", key=f"kb_prog_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="in_progress")
                                st.rerun()
                            if b2.button("✔️", key=f"kb_done_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="done")
                                st.rerun()
                        else:
                            if st.button("✔️", key=f"kb_fin_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="done")
                                st.rerun()

        if done_tasks:
            st.write("")
            done_exp_label = (
                f"✅ Đã hoàn thành ({len(done_tasks)})"
                if cur_lang == "vi"
                else f"✅ Completed ({len(done_tasks)})"
            )
            clear_btn_label = (
                "🧹 Dọn tất cả đã xong"
                if cur_lang == "vi"
                else "🧹 Clear all completed"
            )
            with st.expander(done_exp_label, expanded=False):
                ch_l, ch_r = st.columns([4.2, 1.5])
                if ch_r.button(clear_btn_label, key="clear_all_done_tasks", use_container_width=True):
                    for dt_item in done_tasks:
                        try:
                            _safe_delete_task(dt_item["workspace_id"], int(dt_item["id"]))
                        except Exception:
                            pass
                    st.rerun()

                for t in done_tasks:
                    ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
                    with st.container(border=True):
                        dc1, dc2, dc3 = st.columns([5.2, 0.7, 0.7], vertical_alignment="center")
                        dc1.markdown(
                            f'<div class="done-row-title">#{t["id"]} {html.escape(str(t["title"]))}</div>'
                            f'<div class="done-row-meta">'
                            f'{badge_html(ws_label, "tag-ws")}'
                            f'<span>📅 {_fmt_date(t.get("deadline"))}</span>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                        if dc2.button(
                            "↩️",
                            key=f"kb_reopen_{t['id']}",
                            help="Mở lại" if cur_lang == "vi" else "Reopen",
                            use_container_width=True,
                        ):
                            update_task_from_ui(t["workspace_id"], t["id"], status="todo")
                            st.rerun()
                        if dc3.button(
                            "🗑️",
                            key=f"kb_del_done_{t['id']}",
                            help="Xóa" if cur_lang == "vi" else "Delete",
                            use_container_width=True,
                        ):
                            try:
                                _safe_delete_task(t["workspace_id"], int(t["id"]))
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

    else:
        hide_done = st.checkbox(
            "Ẩn task đã hoàn thành" if cur_lang == "vi" else "Hide completed tasks",
            value=True,
            key="table_hide_done_tasks",
        )
        table_tasks = active_tasks if hide_done else all_tasks

        if not table_tasks:
            render_callout("No active tasks.", variant="muted")
        else:
            editable_rows = [
                {
                    "id": t["id"],
                    "workspace_id": t["workspace_id"],
                    "title": t["title"],
                    "priority": t.get("priority") or "medium",
                    "status": t.get("status") if t.get("status") in ("todo", "in_progress", "done") else "todo",
                    "deadline": _fmt_date(t.get("deadline")) if t.get("deadline") else "",
                }
                for t in table_tasks
            ]
            edited_rows = st.data_editor(
                editable_rows,
                use_container_width=True,
                hide_index=True,
                num_rows="fixed",
                column_config={
                    "id": st.column_config.NumberColumn("ID", disabled=True, width="small"),
                    "workspace_id": st.column_config.TextColumn("Workspace", disabled=True),
                    "title": st.column_config.TextColumn("Title", width="large", required=True),
                    "priority": st.column_config.SelectboxColumn(
                        "Priority", options=["low", "medium", "high", "urgent"], required=True
                    ),
                    "status": st.column_config.SelectboxColumn(
                        "Status", options=["todo", "in_progress", "done"], required=True
                    ),
                    "deadline": st.column_config.TextColumn("Deadline (YYYY-MM-DD)"),
                },
                key="tasks_inline_editor",
            )

            if st.button("💾 Save Table", type="primary"):
                orig_by_id = {r["id"]: r for r in editable_rows}
                changed_count = 0
                errors: list[str] = []
                for row in edited_rows:
                    orig = orig_by_id.get(row["id"])
                    if not orig or row == orig:
                        continue
                    try:
                        update_task_from_ui(
                            workspace_id=row["workspace_id"],
                            task_id=int(row["id"]),
                            title=row["title"] if row["title"] != orig["title"] else None,
                            priority=row["priority"] if row["priority"] != orig["priority"] else None,
                            status=row["status"] if row["status"] != orig["status"] else None,
                            deadline=row["deadline"] if row["deadline"] != orig["deadline"] else None,
                        )
                        changed_count += 1
                    except Exception as exc:
                        errors.append(f"Task #{row['id']}: {exc}")

                if errors:
                    for err in errors:
                        st.error(err)
                elif changed_count:
                    st.success(f"Saved {changed_count} change(s).")
                    st.rerun()
                else:
                    st.info("No changes.")

# ==============================================================================
# PAGE 4: LICH HOC & GOOGLE CALENDAR (NOTION CALENDAR + DIALOG SETTINGS)
# ==============================================================================
elif active_page == "schedule":
    render_page_header(
        breadcrumb=tr("cal_breadcrumb"),
        title=tr("schedule_title"),
        subtitle=tr("schedule_sub"),
    )

    cal_fb = st.session_state.pop("cal_feedback", None)
    if cal_fb:
        fb_kind, fb_msg = cal_fb
        if fb_kind == "success":
            st.success(fb_msg)
        else:
            st.error(fb_msg)

    is_dark_theme = st.session_state["ui_theme_mode"] == "dark"
    is_mono_font = st.session_state["ui_font_mode"] == "mono"

    categories = calendar_category_service.list_categories()
    cat_by_id = {c["id"]: c for c in categories}
    cat_options: list[int | None] = [None] + [c["id"] for c in categories]

    def _fmt_cat_opt(cid: int | None) -> str:
        if cid is None or cid not in cat_by_id:
            return tr("cal_cat_none")
        return f"● {cat_by_id[cid]['name']}"

    bar_l, bar_m, bar_r = st.columns([1.8, 2.0, 1.5])
    with bar_l:
        cal_view = st.radio(
            "View:",
            options=["grid", "table"],
            format_func=lambda v: tr("cal_view_grid") if v == "grid" else tr("cal_view_table"),
            horizontal=True,
            label_visibility="collapsed",
            key="schedule_view_mode",
        )
    with bar_m:
        if cal_status["google_token_authorized"]:
            include_google = st.checkbox(
                tr("include_google"),
                value=True,
            )
        elif cal_status["google_credentials_found"]:
            include_google = False
            if st.button(tr("cal_connect_btn"), key="page_connect_gcal", use_container_width=True):
                try:
                    calendar_service.connect_google_calendar()
                    st.session_state["cal_feedback"] = ("success", tr("cal_connected_ok"))
                    st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        else:
            include_google = st.checkbox(
                tr("include_google"),
                value=False,
                disabled=True,
                help=tr("cal_no_creds"),
            )
    with bar_r:
        if cal_view == "grid":
            if st.button(tr("cal_manage_cats"), key="toggle_cat_mgr", use_container_width=True):
                st.session_state["show_cat_mgr"] = not st.session_state.get("show_cat_mgr", False)
                st.rerun()

    if cal_view == "grid" and categories:
        legend_fg = "#9B9A97" if is_dark_theme else "#787774"
        legend_items = "".join(
            f'<span style="display:inline-flex;align-items:center;gap:5px;">'
            f'<span style="display:inline-block;width:9px;height:9px;border-radius:3px;'
            f'background:{c["color_hex"]};"></span>{c["name"]}</span>'
            for c in categories
        )
        st.markdown(
            f'<div style="display:flex;flex-wrap:wrap;gap:14px;margin:0.15rem 0 0.65rem 0;'
            f'font-size:0.78rem;color:{legend_fg};">{legend_items}</div>',
            unsafe_allow_html=True,
        )

    if cal_view == "grid" and st.session_state.get("show_cat_mgr", False):
        with st.container(border=True):
            st.markdown(f"**{tr('cal_manage_cats')}**")

            ac1, ac2, ac3 = st.columns([0.55, 3.2, 1.0])
            new_cat_color = ac1.color_picker(
                "Color", value="#3B82F6", label_visibility="collapsed", key="new_cat_color"
            )
            new_cat_name = ac2.text_input(
                "Name",
                placeholder=tr("cal_cat_name_ph"),
                label_visibility="collapsed",
                key="new_cat_name",
            )
            if ac3.button(tr("cal_cat_add_btn"), type="primary", key="btn_add_cat", use_container_width=True):
                try:
                    calendar_category_service.create_category(new_cat_name, new_cat_color)
                    st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            for cat in categories:
                cid = cat["id"]
                ec1, ec2, ec3, ec4 = st.columns([0.55, 3.2, 0.5, 0.5])
                picked_hex = ec1.color_picker(
                    "Color",
                    value=cat["color_hex"],
                    label_visibility="collapsed",
                    key=f"cat_col_{cid}",
                )
                edited_name = ec2.text_input(
                    "Name",
                    value=cat["name"],
                    label_visibility="collapsed",
                    key=f"cat_name_{cid}",
                )
                if ec3.button(tr("cal_cat_save_btn"), key=f"cat_save_{cid}", use_container_width=True):
                    try:
                        calendar_category_service.update_category(cid, edited_name, picked_hex)
                        st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
                if ec4.button("🗑️", key=f"cat_del_{cid}", use_container_width=True):
                    calendar_category_service.delete_category(cid)
                    st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                    st.rerun()

    if cal_view == "grid":
        if st_calendar is None:
            render_callout(
                "Missing <code>streamlit-calendar</code>. Run <code>update.bat</code> or "
                "<code>pip install streamlit-calendar</code> and restart the app.",
                variant="warn",
            )
        else:
            picked_ev = st.session_state.pop("cal_selected_event", None)
            if picked_ev:
                _open_event_settings_dialog(picked_ev, categories, cur_lang)

            quick_slot = st.session_state.get("cal_quick_slot")
            if quick_slot:
                q_start, q_end = quick_slot
                with st.container(border=True):
                    st.markdown(
                        f"**{tr('cal_quick_add_title')}** · `{_fmt_dt(q_start)}` → `{_fmt_dt(q_end)}`"
                    )
                    if not workspaces:
                        st.warning(tr("cal_no_ws_warn"))
                        if st.button(tr("cal_cancel_btn"), key="cancel_qslot_nows"):
                            st.session_state.pop("cal_quick_slot", None)
                            st.rerun()
                    else:
                        with st.form("cal_quick_add_form"):
                            qa1, qa2, qa3 = st.columns([2.0, 1.3, 1.3])
                            qa_title = qa1.text_input(
                                "Title",
                                placeholder=tr("cal_title_placeholder"),
                                label_visibility="collapsed",
                            )
                            qa_ws = qa2.selectbox(
                                "Workspace",
                                options=[w["id"] for w in workspaces],
                                format_func=lambda wid: ws_name_map.get(wid, wid),
                                label_visibility="collapsed",
                            )
                            qa_cat = qa3.selectbox(
                                tr("cal_cat_label"),
                                options=cat_options,
                                format_func=_fmt_cat_opt,
                                label_visibility="collapsed",
                            )
                            qa4, qa5, qa6 = st.columns([2.4, 0.8, 0.8])
                            qa_sync = qa4.checkbox(
                                tr("cal_sync_google"),
                                value=bool(cal_status["google_token_authorized"]),
                                disabled=not cal_status["google_token_authorized"],
                            )
                            save_clicked = qa5.form_submit_button(
                                tr("cal_create_btn"), type="primary", use_container_width=True
                            )
                            cancel_clicked = qa6.form_submit_button(
                                tr("cal_cancel_btn"), use_container_width=True
                            )

                            if cancel_clicked:
                                st.session_state.pop("cal_quick_slot", None)
                                st.rerun()
                            elif save_clicked:
                                if not qa_title.strip():
                                    st.warning(tr("cal_title_placeholder"))
                                else:
                                    try:
                                        created = calendar_service.create_schedule_block(
                                            workspace_id=qa_ws,
                                            title=qa_title.strip(),
                                            start_time=q_start,
                                            end_time=q_end,
                                            category_id=qa_cat,
                                            sync_to_google=qa_sync,
                                            confirmed_by_user=True,
                                        )
                                        st.session_state.pop("cal_quick_slot", None)
                                        st.session_state["cal_feedback"] = (
                                            "success",
                                            f"{tr('cal_created')}: **{created['title']}** "
                                            f"({_fmt_dt(created['start_time'])} → {_fmt_dt(created['end_time'])})",
                                        )
                                        st.session_state["cal_nonce"] = st.session_state.get("cal_nonce", 0) + 1
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(str(exc))

            grid_start = (now_dt - timedelta(days=14)).strftime("%Y-%m-%d")
            grid_end = (now_dt + timedelta(days=45)).strftime("%Y-%m-%d")

            try:
                blocks = calendar_service.list_schedule_blocks(
                    start_date=grid_start,
                    end_date=grid_end,
                    include_google=include_google,
                )
            except Exception as exc:
                st.error(str(exc))
                blocks = []

            gc_cat_map = calendar_category_service.get_google_event_category_map()
            ev_meta_map: dict[str, dict] = {}
            fc_events: list[dict] = []

            for idx, b in enumerate(blocks):
                is_wb = b.get("source") == "workbench_sqlite" and b.get("id") is not None
                if is_wb:
                    ev_id = f"wb_{b['id']}"
                    ws_label = ws_name_map.get(b["workspace_id"], b["workspace_id"])
                    display_title = f"{b['title']} · {ws_label}"
                    cid = b.get("category_id")
                    default_hex = "#2383E2"
                    can_edit = True
                else:
                    g_id = b.get("google_event_id")
                    ev_id = f"gc_{g_id}" if g_id else f"ext_{idx}"
                    display_title = b["title"]
                    cid = gc_cat_map.get(g_id) if g_id else None
                    default_hex = "#8E8D8A"
                    can_edit = bool(g_id)

                base_hex = cat_by_id[cid]["color_hex"] if cid in cat_by_id else default_hex
                bg_rgba = calendar_category_service.hex_to_rgba(
                    base_hex, 0.24 if is_dark_theme else 0.16
                )
                txt_col = "#F0F0F0" if is_dark_theme else "#1F1E1B"

                ev_meta_map[ev_id] = {
                    "id": ev_id,
                    "title": b["title"],
                    "start": b["start_time"],
                    "end": b["end_time"],
                    "category_id": cid,
                }
                fc_events.append(
                    {
                        "id": ev_id,
                        "title": display_title,
                        "start": b["start_time"],
                        "end": b["end_time"],
                        "editable": can_edit,
                        "backgroundColor": bg_rgba,
                        "borderColor": base_hex,
                        "textColor": txt_col,
                    }
                )

            fc_font = (
                "'IBM Plex Mono', ui-monospace, SFMono-Regular, monospace"
                if is_mono_font
                else "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
            )

            fc_options = {
                "locale": "vi" if cur_lang == "vi" else "en",
                "initialView": "timeGridWeek",
                "firstDay": 1,
                "editable": True,
                "eventStartEditable": True,
                "eventDurationEditable": True,
                "selectable": True,
                "selectMirror": True,
                "allDaySlot": False,
                "nowIndicator": True,
                "expandRows": True,
                "slotMinTime": "07:00:00",
                "slotMaxTime": "23:00:00",
                "slotDuration": "00:30:00",
                "slotLabelInterval": "01:00:00",
                "scrollTime": "07:30:00",
                "height": 610,
                "slotLabelFormat": {"hour": "2-digit", "minute": "2-digit", "hour12": False},
                "eventTimeFormat": {"hour": "2-digit", "minute": "2-digit", "hour12": False},
                "buttonText": {
                    "today": tr("cal_btn_today"),
                    "week": tr("cal_btn_week"),
                    "day": tr("cal_btn_day"),
                    "month": tr("cal_btn_month"),
                },
                "headerToolbar": {
                    "left": "prev,next today",
                    "center": "title",
                    "right": "timeGridWeek,timeGridDay,dayGridMonth",
                },
            }

            if is_dark_theme:
                p_bg, p_hdr, p_fg, p_muted = "#191919", "#202020", "#E3E3E3", "#8E8D8A"
                p_line, p_minor, p_outer = "rgba(255,255,255,0.07)", "rgba(255,255,255,0.03)", "#2D2D2D"
                p_today, p_btn_bg, p_btn_hov, p_btn_act = "rgba(35,131,226,0.07)", "transparent", "#2A2A2A", "#2F2F2F"
                p_scroll = "#3A3A3A"
            else:
                p_bg, p_hdr, p_fg, p_muted = "#FFFFFF", "#F7F7F5", "#37352F", "#787774"
                p_line, p_minor, p_outer = "#EFEFED", "#F7F7F5", "#E4E3DF"
                p_today, p_btn_bg, p_btn_hov, p_btn_act = "rgba(47,111,222,0.05)", "transparent", "#F1F1EF", "#E6E5E1"
                p_scroll = "#D3D1CB"

            fc_css = f"""
                @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Inter:wght@400;500;600&display=swap');

                .fc, .fc *:not(.fc-icon) {{
                    font-family: {fc_font} !important;
                }}
                .fc {{ background: {p_bg}; color: {p_fg}; }}
                .fc-header-toolbar {{ margin-bottom: 0.75rem !important; padding: 0 2px; }}
                .fc-toolbar-title {{ font-size: 0.96rem !important; font-weight: 600 !important; color: {p_fg} !important; }}
                .fc-button-primary {{
                    background-color: {p_btn_bg} !important;
                    border: 1px solid {p_outer} !important;
                    color: {p_muted} !important;
                    font-size: 0.78rem !important;
                    font-weight: 500 !important;
                    padding: 4px 10px !important;
                    border-radius: 6px !important;
                    box-shadow: none !important;
                    text-transform: none !important;
                }}
                .fc-button-primary:hover {{ background-color: {p_btn_hov} !important; color: {p_fg} !important; }}
                .fc-button-primary.fc-button-active {{ background-color: {p_btn_act} !important; color: {p_fg} !important; font-weight: 600 !important; }}
                .fc-button-group > .fc-button {{ border-radius: 0 !important; }}
                .fc-button-group > .fc-button:first-child {{ border-top-left-radius: 6px !important; border-bottom-left-radius: 6px !important; }}
                .fc-button-group > .fc-button:last-child {{ border-top-right-radius: 6px !important; border-bottom-right-radius: 6px !important; }}
                .fc-scrollgrid {{ border: 1px solid {p_outer} !important; border-radius: 10px !important; overflow: hidden !important; }}
                .fc-theme-standard td, .fc-theme-standard th {{ border-color: {p_line} !important; }}
                .fc-timegrid-slot-minor {{ border-top-style: dotted !important; border-top-color: {p_minor} !important; }}
                .fc-col-header-cell {{ background: {p_hdr} !important; padding: 7px 0 !important; font-size: 0.76rem !important; font-weight: 600 !important; color: {p_muted} !important; }}
                .fc-col-header-cell.fc-day-today {{ color: #2383E2 !important; }}
                .fc-timegrid-slot-label {{ color: {p_muted} !important; font-size: 0.72rem !important; vertical-align: top !important; padding-top: 2px !important; }}
                .fc-day-today {{ background-color: {p_today} !important; }}
                .fc-v-event {{
                    border-style: solid !important;
                    border-top-width: 0 !important;
                    border-right-width: 0 !important;
                    border-bottom-width: 0 !important;
                    border-left-width: 3px !important;
                    border-radius: 5px !important;
                    padding: 2px 5px !important;
                    box-shadow: none !important;
                    cursor: pointer !important;
                }}
                .fc-event-main {{ overflow: hidden !important; line-height: 1.28 !important; }}
                .fc-event-time {{ font-size: 0.68rem !important; opacity: 0.85 !important; font-weight: 500 !important; }}
                .fc-event-title {{ font-size: 0.75rem !important; font-weight: 600 !important; }}
                .fc-timegrid-now-indicator-line {{ border-color: #EB5757 !important; border-width: 1.5px !important; }}
                .fc-timegrid-now-indicator-arrow {{ border-color: #EB5757 !important; }}
                ::-webkit-scrollbar {{ width: 6px; height: 6px; }}
                ::-webkit-scrollbar-track {{ background: transparent; }}
                ::-webkit-scrollbar-thumb {{ background: {p_scroll}; border-radius: 99px; }}
            """

            cal_nonce = st.session_state.get("cal_nonce", 0)
            cal_state = st_calendar(
                events=fc_events,
                options=fc_options,
                custom_css=fc_css,
                callbacks=["eventChange", "select", "eventClick"],
                key=(
                    f"notion_cal_{st.session_state['ui_theme_mode']}_"
                    f"{st.session_state['ui_font_mode']}_{cur_lang}_{cal_nonce}"
                ),
            )

            if cal_state:
                cb_type = cal_state.get("callback")

                if cb_type == "eventChange":
                    changed_ev = cal_state.get("eventChange", {}).get("event", {})
                    ev_id = str(changed_ev.get("id", ""))
                    new_start = changed_ev.get("start")
                    new_end = changed_ev.get("end")
                    sig = f"{ev_id}|{new_start}|{new_end}"

                    if new_start and new_end and sig != st.session_state.get("last_cal_event_sig"):
                        st.session_state["last_cal_event_sig"] = sig
                        try:
                            if ev_id.startswith("wb_"):
                                updated = calendar_service.reschedule_schedule_block(
                                    block_id=int(ev_id[3:]),
                                    new_start_time=new_start,
                                    new_end_time=new_end,
                                    check_google=include_google,
                                )
                            elif ev_id.startswith("gc_"):
                                updated = calendar_service.reschedule_google_event(
                                    google_event_id=ev_id[3:],
                                    new_start_time=new_start,
                                    new_end_time=new_end,
                                )
                            else:
                                updated = None

                            if updated:
                                st.session_state["cal_feedback"] = (
                                    "success",
                                    f"{tr('cal_rescheduled')}: **{updated['title']}** "
                                    f"({_fmt_dt(updated['start_time'])} → {_fmt_dt(updated['end_time'])})",
                                )
                        except Exception as exc:
                            st.session_state["cal_feedback"] = ("error", str(exc))
                        st.session_state["cal_nonce"] = cal_nonce + 1
                        st.rerun()

                elif cb_type == "eventClick":
                    clicked_ev = cal_state.get("eventClick", {}).get("event", {})
                    ev_id = str(clicked_ev.get("id", ""))
                    click_sig = f"clk|{ev_id}|{clicked_ev.get('start')}|{cal_nonce}"
                    if ev_id in ev_meta_map and click_sig != st.session_state.get("last_cal_click_sig"):
                        st.session_state["last_cal_click_sig"] = click_sig
                        st.session_state["cal_selected_event"] = ev_meta_map[ev_id]
                        st.rerun()

                elif cb_type == "select":
                    sel = cal_state.get("select", {})
                    s_start = sel.get("start")
                    s_end = sel.get("end")
                    sel_sig = f"sel|{s_start}|{s_end}"
                    if s_start and s_end and sel_sig != st.session_state.get("last_cal_select_sig"):
                        st.session_state["last_cal_select_sig"] = sel_sig
                        st.session_state["cal_quick_slot"] = (s_start, s_end)
                        st.rerun()

    else:
        days_range = st.radio(
            "Range:",
            options=[7, 14, 30],
            format_func=lambda d: f"{d} {tr('days_suffix')}",
            horizontal=True,
        )
        today_str = now_dt.strftime("%Y-%m-%d")
        end_str = (now_dt + timedelta(days=days_range)).strftime("%Y-%m-%d")

        try:
            blocks = calendar_service.list_schedule_blocks(
                start_date=today_str,
                end_date=end_str,
                include_google=include_google,
            )
            if blocks:
                st.dataframe(
                    [
                        {
                            "Source": "Google Calendar" if b.get("source") == "google_calendar" else "Workbench",
                            "Workspace": (
                                ws_name_map.get(b["workspace_id"], b["workspace_id"])
                                if b.get("workspace_id")
                                else tr("personal_cal")
                            ),
                            "Title": b["title"],
                            "Start": _fmt_dt(b["start_time"]),
                            "End": _fmt_dt(b["end_time"]),
                            "Status": b.get("sync_status", "synced"),
                        }
                        for b in blocks
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                render_callout(f"No schedule blocks in the next {days_range} days.", variant="muted")
        except Exception as exc:
            st.error(str(exc))

# ==============================================================================
# PAGE 5: MON HOC CHUYEN NGANH (UPLOAD + L0/L1/L2 INDEX + TIEN DO CHUONG)
# ==============================================================================
elif active_page == "subject":
    render_page_header(
        breadcrumb="AI Workbench / Subjects",
        title=tr("subject_title"),
        subtitle=tr("subject_sub"),
    )

    subject_workspaces = [w for w in workspaces if w["type"] == "subject"]
    if not subject_workspaces:
        render_callout("No subject workspaces yet.", variant="muted")
    else:
        sub_id = st.selectbox(
            "Subject:",
            options=[w["id"] for w in subject_workspaces],
            format_func=lambda wid: ws_name_map.get(wid, wid),
        )
        ctx = subject_service.get_subject_context(sub_id)
        prof = ctx["profile"]

        render_callout(
            f"<b>{prof.get('subject_name', ws_name_map.get(sub_id, sub_id))}</b> &nbsp;·&nbsp; "
            f"Code: <code>{prof.get('course_code') or '—'}</code> &nbsp;·&nbsp; "
            f"Term: <code>{prof.get('semester') or '—'}</code> &nbsp;·&nbsp; "
            f"ID: <code>{sub_id}</code>"
        )

        sc1, sc2 = st.columns([1.05, 1.15], gap="medium")
        with sc1:
            st.markdown('<div class="notion-section-title">Sources (PDF / MD / TXT)</div>', unsafe_allow_html=True)
            uploaded_files = st.file_uploader(
                "Upload slides or notes:",
                type=["pdf", "md", "txt"],
                accept_multiple_files=True,
                key=f"uploader_{sub_id}_{st.session_state['uploader_nonce']}",
            )
            if uploaded_files:
                saved_names: list[str] = []
                for uf in uploaded_files:
                    try:
                        workspace_admin_service.save_uploaded_source_file(sub_id, uf.name, uf.getvalue())
                        saved_names.append(uf.name)
                    except Exception as exc:
                        st.error(f"{uf.name}: {exc}")
                if saved_names:
                    subject_index_service.sync_subject_index(sub_id, force=False)
                    st.session_state["uploader_nonce"] += 1
                    st.success(f"Uploaded & indexed: {', '.join(saved_names)}")
                    st.rerun()

            docs = subject_service.list_source_documents(sub_id)
            if docs:
                for doc in docs:
                    dc1, dc2 = st.columns([5, 1])
                    dc1.markdown(f"📄 `{doc['filename']}` · *{doc['size_kb']} KB*")
                    if dc2.button("🗑️", key=f"del_src_{sub_id}_{doc['filename']}"):
                        workspace_admin_service.delete_subject_file(sub_id, "sources", doc["filename"])
                        subject_index_service.sync_subject_index(sub_id, force=False)
                        st.rerun()
            else:
                render_callout("No source files yet.", variant="muted")

            # Khoi chi muc L0/L1 (M10.2)
            idx_data = subject_index_service.get_l0_index(sub_id)
            ih1, ih2 = st.columns([1.7, 2.3])
            ih1.markdown(
                f'<div class="notion-section-title">{tr("idx_title")} ({idx_data["file_count"]})</div>',
                unsafe_allow_html=True,
            )
            if ih2.button(tr("idx_sync_btn"), key=f"sync_idx_{sub_id}", use_container_width=True):
                subject_index_service.sync_subject_index(sub_id, force=True)
                st.success(tr("idx_synced_ok"))
                st.rerun()

            if idx_data["files"]:
                with st.expander(tr("idx_inspect_exp"), expanded=False):
                    for it in idx_data["files"]:
                        st.markdown(
                            f"- **`{it['filename']}`** *({it['unit_count']} {it['unit_label']})*: "
                            f"{it['l0_abstract']}"
                        )
                    st.divider()
                    picked_idx_file = st.selectbox(
                        tr("idx_pick_file"),
                        options=[it["filename"] for it in idx_data["files"]],
                        key=f"pick_l1_{sub_id}",
                    )
                    if picked_idx_file:
                        st.markdown(subject_index_service.get_l1_overview(sub_id, picked_idx_file))

        with sc2:
            st.markdown('<div class="notion-section-title">Chapter Progress</div>', unsafe_allow_html=True)
            progress_rows = ctx["study_progress"]
            mastery_map = MASTERY_LABELS.get(cur_lang, MASTERY_LABELS["en"])
            if progress_rows:
                formatted_progress = [
                    {
                        "Chapter": r.get("chapter_code") or "—",
                        "Title": r.get("chapter_title") or "—",
                        "Mastery": mastery_map.get(r.get("mastery_status", ""), r.get("mastery_status") or "—"),
                        "Notes": r.get("weak_points") or "—",
                        "Updated": _fmt_dt(r.get("last_studied_at") or r.get("updated_at")),
                    }
                    for r in progress_rows
                ]
                st.dataframe(formatted_progress, use_container_width=True, hide_index=True)

                del_p1, del_p2 = st.columns([3.5, 1.5])
                ch_to_del = del_p1.selectbox(
                    "Delete chapter:",
                    options=[r["chapter_code"] for r in progress_rows],
                    format_func=lambda code: next(
                        f"{r['chapter_code']} — {r.get('chapter_title', '')}"
                        for r in progress_rows
                        if r["chapter_code"] == code
                    ),
                    label_visibility="collapsed",
                    key=f"sel_del_ch_{sub_id}",
                )
                if del_p2.button("🗑️", key=f"btn_del_ch_{sub_id}", use_container_width=True):
                    workspace_admin_service.delete_study_progress_chapter(sub_id, ch_to_del)
                    st.rerun()
            else:
                render_callout("No chapter progress yet.", variant="muted")

        st.markdown('<div class="notion-section-title">Confirmed Notes</div>', unsafe_allow_html=True)
        notes = ctx["confirmed_notes_index"]
        if notes:
            nc1, nc2 = st.columns([5, 1])
            selected_note = nc1.selectbox("Note:", notes, label_visibility="collapsed")
            if nc2.button("🗑️", key=f"del_note_{sub_id}_{selected_note}", use_container_width=True):
                workspace_admin_service.delete_subject_file(sub_id, "confirmed_notes", selected_note)
                st.rerun()

            note_data = subject_service.read_confirmed_note(sub_id, selected_note)
            with st.container(border=True):
                st.markdown('<div class="note-reader">', unsafe_allow_html=True)
                st.markdown(note_data["content"])
                st.markdown("</div>", unsafe_allow_html=True)
        else:
            render_callout("No confirmed notes yet.", variant="muted")

# ==============================================================================
# PAGE 6: HO SO CA NHAN & BO NHO AGENT (M10.1)
# ==============================================================================
elif active_page == "memory":
    render_page_header(
        breadcrumb="AI Workbench / Memory",
        title=tr("memory_title"),
        subtitle=tr("memory_sub"),
    )

    tab_prof, tab_mem = st.tabs([tr("memory_profile_tab"), tr("memory_items_tab")])

    with tab_prof:
        cur_profile = memory_service.get_profile(lang=cur_lang)
        edited_profile = st.text_area(
            "profile.md",
            value=cur_profile,
            height=300,
            label_visibility="collapsed",
            key=f"memory_profile_editor_{cur_lang}",
        )
        if st.button(tr("memory_save_profile"), type="primary", key="btn_save_profile"):
            memory_service.save_profile(edited_profile)
            st.success(tr("memory_profile_saved"))
            st.rerun()

    with tab_mem:
        with st.form("add_memory_form", clear_on_submit=True):
            mc1, mc2, mc3 = st.columns([3.2, 1.2, 1.1])
            m_text = mc1.text_input(
                "Memory",
                placeholder=tr("memory_add_ph"),
                label_visibility="collapsed",
            )
            m_cat = mc2.selectbox(
                "Category",
                options=["preference", "schedule", "study", "project", "general"],
                label_visibility="collapsed",
            )
            if mc3.form_submit_button(tr("memory_add_btn"), type="primary", use_container_width=True):
                if m_text.strip():
                    memory_service.add_memory(m_text.strip(), category=m_cat, source="user")
                    st.rerun()

        memories = memory_service.list_memories()
        if not memories:
            render_callout(tr("memory_empty"), variant="muted")
        else:
            for item in memories:
                with st.container(border=True):
                    r1, r2 = st.columns([6, 0.7])
                    r1.markdown(
                        f'{badge_html(item.get("category", "general"), "tag-ws")} '
                        f'&nbsp;{html.escape(str(item["content"]))}',
                        unsafe_allow_html=True,
                    )
                    r1.caption(f"{item.get('source', 'user')} · {_fmt_dt(item.get('created_at'))}")
                    if r2.button("✕", key=f"del_mem_{item['id']}", use_container_width=True):
                        memory_service.delete_memory(item["id"])
                        st.rerun()