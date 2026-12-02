from __future__ import annotations

import os
import threading
from datetime import datetime, timedelta

import streamlit as st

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
    calendar_service,
    chat_service,
    project_wiki_service,
    quick_note_service,
    search_service,
    subject_service,
    task_service,
    workspace_admin_service,
    workspace_service,
)
from src.ui.agent_runner import AGENT_REGISTRY, WorkbenchAgentClient
from src.ui.i18n import t as _t
from src.ui.styles import (
    STATUS_LABELS,
    apply_notion_theme,
    badge_html,
    priority_badge_html,
    render_callout,
    render_page_header,
    render_workspace_card,
    status_badge_html,
)
from src.ui.task_helpers import update_task_from_ui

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

QUICK_PROMPTS = {
    "vi": {
        "student_agent": [
            "Cho tôi xem khoảng giờ trống ngày mai",
            "Tổng quan các workspace và deadline tuần này",
            "Tạo workspace môn học 'Mạch điện tử' mã CE124",
        ],
        "subject_agent": [
            "Liệt kê các tài liệu hiện có trong môn học",
            "Tóm tắt nội dung trọng tâm tài liệu mới nhất",
            "Tạo 3 câu hỏi ôn tập từ tài liệu hiện có",
        ],
    },
    "en": {
        "student_agent": [
            "Show my free time slots tomorrow",
            "Overview of my workspaces and deadlines this week",
            "Create a subject workspace 'Digital Logic' code CS201",
        ],
        "subject_agent": [
            "List all available source documents in this subject",
            "Summarize the key concepts from the latest document",
            "Create 3 practice questions from my study materials",
        ],
    },
}

MASTERY_LABELS = {
    "not_started": "Chưa học",
    "learning": "Đang học",
    "practicing": "Đang luyện tập",
    "reviewed": "Đã ôn tập",
    "mastered": "Đã nắm vững",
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


def _render_deadline_rows(tasks: list[dict], ws_name_map: dict[str, str], prefix: str) -> None:
    for t in tasks:
        with st.container(border=True):
            c_info, c_btn = st.columns([6, 1])
            ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
            c_info.markdown(
                f'<div class="deadline-item-title">#{t["id"]} {t["title"]}</div>'
                f'<div class="deadline-item-sub">'
                f'{priority_badge_html(t.get("priority", "medium"))}'
                f'{badge_html(ws_label, "tag-ws")}'
                f'  ·  📅 {t.get("deadline") or "Không hạn"}'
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


_init_state()

now_dt = datetime.now(APP_TZ)
cal_status = calendar_service.get_calendar_connection_status()
inbox_files = handoff_service.list_inbox_files()
workspaces = workspace_service.list_workspaces()
ws_name_map = {w["id"]: w["name"] for w in workspaces}
quick_notes = quick_note_service.list_quick_notes(status="inbox")
cur_lang = st.session_state["ui_lang"]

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
        is_dark = st.session_state["ui_theme_mode"] == "dark"
        if st.button(
            "☀️" if is_dark else "🌙",
            key="toggle_theme_btn",
            help=tr("toggle_theme_help"),
        ):
            st.session_state["ui_theme_mode"] = "light" if is_dark else "dark"
            st.rerun()

    # 1. GLOBAL SEARCH (Go xong bam Enter la tim ngay, khong khung form thua)
    def _on_sidebar_search() -> None:
        q = st.session_state.get("sidebar_search_box", "").strip()
        if q:
            st.session_state["active_search_query"] = q
            st.session_state["active_page"] = "search"

    st.text_input(
        "Tìm kiếm toàn cục",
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

    # 2. QUICK CAPTURE (Ghi chu nhanh + Nho Agent phan loai)
    base_qn_title = tr("quick_notes_title")
    qn_title = f"{base_qn_title} ({len(quick_notes)})" if quick_notes else base_qn_title
    with st.expander(qn_title, expanded=bool(quick_notes)):
        with st.form("quick_capture_form", clear_on_submit=True):
            new_note_text = st.text_input(
                "Ghi nhanh ý tưởng / việc vặt:",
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
                nc1.caption(f"• {qn['content']}")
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
                    "bằng cách tạo task phù hợp, sau đó gọi `mark_quick_note_processed_tool` "
                    "cho từng ghi chú đã xử lý xong:"
                ]
                for qn in quick_notes:
                    lines.append(f"- [Note #{qn['id']}] {qn['content']}")
                st.session_state["selected_chat_agent"] = "student_agent"
                st.session_state["pending_chat_prompt"] = "\n".join(lines)
                st.session_state["active_page"] = "chat"
                st.rerun()
        else:
            st.caption(tr("quick_note_empty"))

    st.divider()

    cal_dot = tr("cal_ready") if cal_status["google_token_authorized"] else tr("cal_local")
    st.caption(cal_dot)

    with st.expander(tr("settings_title"), expanded=False):
        lang_choice = st.radio(
            tr("lang_label"),
            options=["vi", "en"],
            index=0 if st.session_state["ui_lang"] == "vi" else 1,
            format_func=lambda x: "🇻🇳 Tiếng Việt" if x == "vi" else "🇬🇧 English",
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
            format_func=lambda x: "Notion Mono" if x == "mono" else "Notion Sans",
            horizontal=True,
            key="font_mode_selector",
        )
        if font_choice != st.session_state["ui_font_mode"]:
            st.session_state["ui_font_mode"] = font_choice
            st.rerun()

        st.caption(f"**Student Agent:** `{STUDENT_AGENT_MODEL}`")
        st.caption(f"**Subject Agent:** `{' → '.join(MODEL_FALLBACK_CHAIN)}`")
        st.caption(f"**Workspaces:** {len(workspaces)}")
        st.caption(f"**Handoff Inbox:** {len(inbox_files)}")

        if st.button(tr("refresh_btn"), key="sidebar_refresh", use_container_width=True):
            st.rerun()

        if st.button(tr("shutdown_btn"), key="sidebar_shutdown", use_container_width=True):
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
        rrender_callout(tr("search_empty_hint"), variant="muted")
    else:
        res = search_service.global_search(query)
        total_hits = sum(len(v) for v in res.values())

        if total_hits == 0:
            render_callout(f"{tr('no_search_hits')} <b>{query}</b>.", variant="muted")
        else:
            st.caption(f"{tr('total_results')}: **{total_hits}**")

            if res["tasks"]:
                st.markdown('<div class="notion-section-title">✅ Tasks</div>', unsafe_allow_html=True)
                _render_deadline_rows(res["tasks"], ws_name_map, prefix="srch_t")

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
# PAGE 1: TONG QUAN (HOME + CAROUSEL + CHI TIET WORKSPACE & PROJECT WIKI)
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
                    _render_deadline_rows(ws_tasks, ws_name_map, prefix=f"det_{selected_ws_id}")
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
                    new_ws_name = wc1.text_input("Name *", placeholder="e.g. Digital Signal Processing")
                    new_ws_type = wc2.selectbox(
                        "Type",
                        options=["subject", "project"],
                        format_func=lambda x: f"📚 {tr('type_subject')}" if x == "subject" else f"💻 {tr('type_project')}",
                    )
                    wc3, wc4 = st.columns(2)
                    new_course_code = wc3.text_input("Course Code", placeholder="e.g. EE301")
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
                render_workspace_card(ws)
                if st.button(tr("open_detail"), key=f"open_ws_{ws_id}", use_container_width=True):
                    st.session_state["selected_workspace_id"] = ws_id
                    st.rerun()

        st.markdown(f'<div class="notion-section-title">{tr("weekly_priority")}</div>', unsafe_allow_html=True)
        c_left, c_right = st.columns(2, gap="medium")

        with c_left:
            st.markdown(f"**{tr('upcoming_7d')}**")
            upcoming = task_service.get_upcoming_tasks(days=7)
            if upcoming:
                _render_deadline_rows(upcoming, ws_name_map, prefix="up")
            else:
                render_callout(tr("no_upcoming"), variant="muted")

        with c_right:
            st.markdown(f"**{tr('overdue_tasks')}**")
            overdue = task_service.get_overdue_tasks()
            if overdue:
                _render_deadline_rows(overdue, ws_name_map, prefix="ov")
            else:
                render_callout(tr("no_overdue"), variant="muted")

# ==============================================================================
# PAGE 2: CHAT AI AGENTS (LUU LICH SU SQLITE + GOI Y NHANH)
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
            chat_service.delete_chat_session(current_sid)
            st.session_state["active_chat_sessions"].pop(selected_agent, None)
            st.rerun()

    st.divider()

    messages = chat_service.get_chat_messages(current_sid)
    prompts_list = QUICK_PROMPTS[cur_lang][selected_agent]

    if not messages:
        st.caption(tr("quick_prompts_hint"))
        q_cols = st.columns(len(prompts_list))
        for idx, (q_col, q_text) in enumerate(zip(q_cols, prompts_list)):
            if q_col.button(q_text, key=f"qp_{selected_agent}_{idx}", use_container_width=True):
                st.session_state["pending_chat_prompt"] = q_text
                st.rerun()

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            tools_used = msg.get("tools_used") or []
            if tools_used:
                with st.expander(f"🛠️ {len(tools_used)} tools", expanded=False):
                    st.code(", ".join(tools_used), language="text")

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
                try:
                    client = _get_client(selected_agent)
                    result = client.send_message(
                        session_id=current_sid,
                        user_text=active_prompt,
                        prior_messages=prior_msgs,
                    )
                    reply = result["reply"]
                    tools_used = result["tools_used"]
                except Exception as exc:
                    reply = f"⚠️ Error: `{exc}`"
                    tools_used = []

            chat_service.append_chat_message(
                current_sid,
                "assistant",
                reply,
                tools_used=tools_used,
            )

        st.rerun()

# ==============================================================================
# PAGE 3: CONG VIEC (KANBAN + INLINE TABLE) & HANDOFF INBOX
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

    st.write("")

    if not all_tasks:
        render_callout("No tasks yet.", variant="muted")

    elif view_mode == "🗂️ Kanban":
        statuses = ["todo", "in_progress", "blocked", "done"]
        k_cols = st.columns(4, gap="small")

        for col, st_key in zip(k_cols, statuses):
            col_tasks = [t for t in all_tasks if t.get("status") == st_key]
            with col:
                st.markdown(
                    f'<div class="kanban-col-header">'
                    f'{status_badge_html(st_key)}'
                    f'<span class="kanban-count">{len(col_tasks)}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                if not col_tasks:
                    st.caption("—")
                for t in col_tasks:
                    with st.container(border=True):
                        ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
                        st.markdown(
                            f'<div class="kanban-card-title">#{t["id"]} {t["title"]}</div>'
                            f'<div>{priority_badge_html(t.get("priority", "medium"))}'
                            f'{badge_html(ws_label, "tag-ws")}</div>'
                            f'<div class="kanban-card-meta">📅 {t.get("deadline") or "—"}</div>',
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
                        elif st_key in ("in_progress", "blocked"):
                            if st.button("✔️", key=f"kb_fin_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="done")
                                st.rerun()
                        else:
                            if st.button("↩️", key=f"kb_reopen_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="todo")
                                st.rerun()

    else:
        editable_rows = [
            {
                "id": t["id"],
                "workspace_id": t["workspace_id"],
                "title": t["title"],
                "priority": t.get("priority") or "medium",
                "status": t.get("status") or "todo",
                "deadline": t.get("deadline") or "",
            }
            for t in all_tasks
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
                    "Status", options=list(STATUS_LABELS.keys()), required=True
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
# PAGE 4: LICH HOC & GOOGLE CALENDAR (7 / 14 / 30 NGAY)
# ==============================================================================
elif active_page == "schedule":
    render_page_header(
        breadcrumb="AI Workbench / Schedule",
        title=tr("schedule_title"),
        subtitle=tr("schedule_sub"),
    )

    sc_c1, sc_c2 = st.columns([2, 2])
    with sc_c1:
        days_range = st.radio(
            "Range:",
            options=[7, 14, 30],
            format_func=lambda d: f"{d} {tr('days_suffix')}",
            horizontal=True,
        )
    with sc_c2:
        st.write("")
        include_google = st.checkbox(
            tr("include_google"),
            value=bool(cal_status["google_token_authorized"]),
            disabled=not cal_status["google_token_authorized"],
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
# PAGE 5: MON HOC CHUYEN NGANH (UPLOAD + XOA FILE + FORMAT TIEN DO CHUONG)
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
            f"<b>{prof.get('subject_name', ws_name_map.get(sub_id, sub_id))}</b>  ·  "
            f"Code: <code>{prof.get('course_code') or '—'}</code>  ·  "
            f"Term: <code>{prof.get('semester') or '—'}</code>  ·  "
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
                    st.session_state["uploader_nonce"] += 1
                    st.success(f"Uploaded: {', '.join(saved_names)}")
                    st.rerun()

            docs = subject_service.list_source_documents(sub_id)
            if docs:
                for doc in docs:
                    dc1, dc2 = st.columns([5, 1])
                    dc1.markdown(f"📄 `{doc['filename']}` · *{doc['size_kb']} KB*")
                    if dc2.button("🗑️", key=f"del_src_{sub_id}_{doc['filename']}"):
                        workspace_admin_service.delete_subject_file(sub_id, "sources", doc["filename"])
                        st.rerun()
            else:
                render_callout("No source files yet.", variant="muted")

        with sc2:
            st.markdown('<div class="notion-section-title">Chapter Progress</div>', unsafe_allow_html=True)
            progress_rows = ctx["study_progress"]
            if progress_rows:
                formatted_progress = [
                    {
                        "Chapter": r.get("chapter_code") or "—",
                        "Title": r.get("chapter_title") or "—",
                        "Mastery": MASTERY_LABELS.get(r.get("mastery_status", ""), r.get("mastery_status") or "—"),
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