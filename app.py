from __future__ import annotations

import os
import threading
from datetime import datetime, timedelta

from datetime import datetime, timedelta

import streamlit as st

from src.config import APP_TZ, MODEL_FALLBACK_CHAIN, STUDENT_AGENT_MODEL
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

apply_notion_theme(
    theme_mode=st.session_state["ui_theme_mode"],
    font_mode=st.session_state["ui_font_mode"],
)
run_migrations()

QUICK_PROMPTS = {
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
        return "Chào buổi sáng"
    if hour < 18:
        return "Chào buổi chiều"
    return "Chào buổi tối"


def _fmt_dt(val: str | None) -> str:
    if not val:
        return "—"
    return str(val).replace("T", " ")[:16]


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
                f' &nbsp;·&nbsp; 📅 {t.get("deadline") or "Không hạn"}'
                f'</div>',
                unsafe_allow_html=True,
            )
            if c_btn.button(
                "✔️",
                key=f"{prefix}_done_{t['id']}",
                help="Đánh dấu hoàn thành",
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
            help="Đổi giao diện Sáng / Tối",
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
        placeholder="🔍 Tìm kiếm... (Enter)",
        label_visibility="collapsed",
        key="sidebar_search_box",
        on_change=_on_sidebar_search,
    )

    inbox_suffix = f"  ({len(inbox_files)})" if inbox_files else ""
    nav_items = [
        ("overview", "🏠  Tổng quan"),
        ("chat", "💬  Chat AI Agents"),
        ("tasks", f"✅  Công việc & Handoff{inbox_suffix}"),
        ("schedule", "📅  Lịch học & Calendar"),
        ("subject", "📚  Môn học (Subject)"),
    ]

    st.markdown('<div class="sidebar-group-label">Không gian làm việc</div>', unsafe_allow_html=True)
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
    qn_title = f"📝 Ghi chú nhanh ({len(quick_notes)})" if quick_notes else "📝 Ghi chú nhanh"
    with st.expander(qn_title, expanded=bool(quick_notes)):
        with st.form("quick_capture_form", clear_on_submit=True):
            new_note_text = st.text_input(
                "Ghi nhanh ý tưởng / việc vặt:",
                placeholder="Vd: Thứ 6 nộp slide mạch điện tử...",
                label_visibility="collapsed",
            )
            if st.form_submit_button("➕ Lưu ghi chú", use_container_width=True):
                if new_note_text.strip():
                    quick_note_service.add_quick_note(new_note_text.strip())
                    st.rerun()

        if quick_notes:
            for qn in quick_notes[:6]:
                nc1, nc2 = st.columns([4.5, 1])
                nc1.caption(f"• {qn['content']}")
                if nc2.button("✕", key=f"del_qn_{qn['id']}", help="Xóa ghi chú"):
                    quick_note_service.delete_quick_note(qn["id"])
                    st.rerun()

            if st.button(
                "🤖 Nhờ Agent phân loại",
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
            st.caption("Chưa có ghi chú nào đang chờ.")

    st.divider()

    cal_dot = (
        "🟢 Google Calendar: Sẵn sàng"
        if cal_status["google_token_authorized"]
        else "⚪ Calendar: Local SQLite"
    )
    st.caption(cal_dot)

with st.expander("⚙️ Cấu hình & Hệ thống", expanded=False):
        font_choice = st.radio(
            "Kiểu chữ (Font):",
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
        st.caption(f"**Workspaces:** {len(workspaces)} đang hoạt động")
        st.caption(f"**Handoff Inbox:** {len(inbox_files)} file chờ")

        if st.button("🔄 Làm mới dữ liệu", key="sidebar_refresh", use_container_width=True):
            st.rerun()

        if st.button("🛑 Tắt Server", key="sidebar_shutdown", use_container_width=True):
            st.warning("Đang tắt server... Bạn có thể đóng cửa sổ này.")
            threading.Timer(0.6, os._exit, args=[0]).start()
            st.stop()

active_page = st.session_state["active_page"]

# ==============================================================================
# PAGE 0: KET QUA TIM KIEM TOAN CUC (GLOBAL SEARCH)
# ==============================================================================
if active_page == "search":
    query = st.session_state.get("active_search_query", "").strip()
    top_b1, _ = st.columns([1.4, 4])
    if top_b1.button("← Quay lại Tổng quan", use_container_width=True):
        st.session_state["active_page"] = "overview"
        st.rerun()

    render_page_header(
        breadcrumb="AI Workbench / Tìm kiếm toàn cục",
        title=f"Kết quả cho: “{query}”" if query else "Tìm kiếm toàn cục",
        subtitle="Quét xuyên suốt Công việc, Ghi chú nhanh, Ghi chú môn học và Lịch sử Handoff.",
    )

    if not query:
        render_callout("Nhập từ khóa vào ô tìm kiếm ở cột trái rồi bấm <b>Tìm kiếm</b>.", variant="muted")
    else:
        res = search_service.global_search(query)
        total_hits = sum(len(v) for v in res.values())

        if total_hits == 0:
            render_callout(f"Không tìm thấy dữ liệu nào khớp với từ khóa <b>{query}</b>.", variant="muted")
        else:
            st.caption(f"Tìm thấy tổng cộng **{total_hits}** kết quả.")

            if res["tasks"]:
                st.markdown('<div class="notion-section-title">✅ Công việc (Tasks)</div>', unsafe_allow_html=True)
                _render_deadline_rows(res["tasks"], ws_name_map, prefix="srch_t")

            if res["confirmed_notes"]:
                st.markdown('<div class="notion-section-title">📚 Ghi chú môn học (Confirmed Notes)</div>', unsafe_allow_html=True)
                for cn in res["confirmed_notes"]:
                    with st.container(border=True):
                        c1, c2 = st.columns([5, 1.3])
                        ws_label = ws_name_map.get(cn["workspace_id"], cn["workspace_id"])
                        c1.markdown(f"**📄 {cn['filename']}** · `{ws_label}`")
                        c1.caption(cn["snippet"])
                        if c2.button("Mở Môn học →", key=f"srch_cn_{cn['workspace_id']}_{cn['filename']}", use_container_width=True):
                            st.session_state["active_page"] = "subject"
                            st.rerun()

            if res["quick_notes"]:
                st.markdown('<div class="notion-section-title">📝 Ghi chú nhanh (Quick Capture)</div>', unsafe_allow_html=True)
                for qn in res["quick_notes"]:
                    with st.container(border=True):
                        st.markdown(f"**#{qn['id']}** ({qn['status']}) — {qn['content']}")
                        st.caption(f"Tạo lúc: {_fmt_dt(qn.get('created_at'))}")

            if res["handoff"]:
                st.markdown('<div class="notion-section-title">📥 Lịch sử Handoff</div>', unsafe_allow_html=True)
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

    # --- CHE DO XEM CHI TIET & CHINH SUA 1 WORKSPACE ---
    if selected_ws_id and selected_ws_id in ws_name_map:
        detail = workspace_admin_service.get_workspace_detail(selected_ws_id)
        ws_type = detail.get("type", "project")

        top_back, _ = st.columns([1.4, 4])
        if top_back.button("← Quay lại Tổng quan", use_container_width=True):
            st.session_state["selected_workspace_id"] = None
            st.rerun()

        render_page_header(
            breadcrumb=f"AI Workbench / Tổng quan / {detail['name']}",
            title=detail["name"],
            subtitle=f"Mã hệ thống: {detail['id']} · Phân loại: {'Môn học' if ws_type == 'subject' else 'Đồ án'}",
        )

        # Neu la Do an: chia 2 tab (Thong tin & Cong viec | Project Wiki)
        if ws_type == "project":
            ws_tab_info, ws_tab_wiki = st.tabs(["⚙️ Thông tin & Công việc", "📖 Project Wiki & Handoff"])
        else:
            ws_tab_info = st.container()
            ws_tab_wiki = None

        with ws_tab_info:
            det_left, det_right = st.columns([1.15, 1], gap="medium")

            with det_left:
                with st.container(border=True):
                    st.markdown("**✏️ Chỉnh sửa thông tin Workspace**")
                    with st.form(f"edit_ws_form_{selected_ws_id}"):
                        e_name = st.text_input("Tên hiển thị", value=detail.get("name") or "")
                        e_desc = st.text_area(
                            "Mô tả ngắn",
                            value=detail.get("description") or "",
                            height=80,
                        )
                        cur_pct = detail.get("progress_percent")
                        e_pct = st.slider(
                            "Tiến độ (%)",
                            min_value=0,
                            max_value=100,
                            value=int(cur_pct) if cur_pct is not None else 0,
                        )
                        if ws_type == "subject":
                            ec1, ec2 = st.columns(2)
                            e_code = ec1.text_input("Mã môn học", value=detail.get("course_code") or "")
                            e_sem = ec2.text_input("Học kỳ", value=detail.get("semester") or "")
                        else:
                            e_code, e_sem = None, None

                        if st.form_submit_button("💾 Lưu thay đổi", type="primary"):
                            try:
                                workspace_admin_service.update_workspace_info(
                                    workspace_id=selected_ws_id,
                                    name=e_name,
                                    description=e_desc,
                                    progress_percent=e_pct,
                                    course_code=e_code,
                                    semester=e_sem,
                                )
                                st.success("Đã cập nhật thông tin workspace.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

                with st.expander("🗑️ Vùng nguy hiểm (Xóa Workspace)", expanded=False):
                    st.caption(
                        "Xóa workspace khỏi SQLite (xóa các task & lịch gắn với workspace này; "
                        "không xóa file tài liệu trên ổ cứng)."
                    )
                    confirm_del = st.checkbox(
                        f"Tôi xác nhận muốn xóa '{detail['name']}'",
                        key=f"chk_del_{selected_ws_id}",
                    )
                    if st.button(
                        "Xóa Workspace này",
                        disabled=not confirm_del,
                        key=f"btn_del_{selected_ws_id}",
                    ):
                        workspace_admin_service.delete_workspace(selected_ws_id)
                        st.session_state["selected_workspace_id"] = None
                        st.session_state["ws_page_idx"] = 0
                        st.rerun()

            with det_right:
                st.markdown('<div class="notion-section-title">Công việc đang mở</div>', unsafe_allow_html=True)
                ws_tasks = [
                    t
                    for t in task_service.list_tasks(workspace_id=selected_ws_id)
                    if t.get("status") != "done"
                ]
                if ws_tasks:
                    _render_deadline_rows(ws_tasks, ws_name_map, prefix=f"det_{selected_ws_id}")
                else:
                    render_callout("Không có công việc đang mở trong workspace này.", variant="muted")

                if ws_type == "subject":
                    st.write("")
                    if st.button("📚 Mở Không gian Môn học (Tài liệu & Ghi chú)", use_container_width=True):
                        st.session_state["active_page"] = "subject"
                        st.rerun()

        # --- TAB PROJECT WIKI (CHI HIEN VOI DO AN) ---
        if ws_tab_wiki is not None:
            with ws_tab_wiki:
                insights = project_wiki_service.get_latest_handoff_insights(selected_ws_id)
                st.markdown('<div class="notion-section-title">Tóm tắt từ Handoff gần nhất</div>', unsafe_allow_html=True)
                if insights["has_data"]:
                    if insights["summary"]:
                        render_callout(
                            f"<b>Cập nhật lúc {_fmt_dt(insights['updated_at'])}:</b> {insights['summary']}"
                        )
                    ic1, ic2 = st.columns(2, gap="medium")
                    with ic1:
                        with st.container(border=True):
                            st.markdown("**🚧 Vướng mắc hiện tại (Blockers)**")
                            if insights["blockers"]:
                                for b in insights["blockers"]:
                                    st.markdown(f"- {b}")
                            else:
                                st.caption("Không có vướng mắc nào được ghi nhận.")
                    with ic2:
                        with st.container(border=True):
                            st.markdown("**🧭 Quyết định kỹ thuật (Decisions)**")
                            if insights["decisions"]:
                                for d in insights["decisions"]:
                                    st.markdown(f"- {d}")
                            else:
                                st.caption("Chưa có quyết định kỹ thuật mới.")
                else:
                    render_callout(
                        "Chưa có báo cáo Handoff nào cho đồ án này. Khi chạy <code>export_handoff.py</code> "
                        "từ Antigravity và nhập vào SQLite, các vướng mắc và quyết định kỹ thuật sẽ hiện tại đây.",
                        variant="muted",
                    )

                st.markdown('<div class="notion-section-title">PROJECT_CONTEXT.md (Đồng bộ trực tiếp với Antigravity)</div>', unsafe_allow_html=True)
                wiki_ctx = project_wiki_service.read_project_context(selected_ws_id)

                with st.expander(
                    f"📁 Thư mục mã nguồn: {wiki_ctx['root_path'] or 'Chưa cấu hình'}",
                    expanded=not bool(wiki_ctx["root_path"]),
                ):
                    with st.form(f"set_root_path_{selected_ws_id}"):
                        new_root = st.text_input(
                            "Đường dẫn thư mục dự án trên máy tính:",
                            value=wiki_ctx["root_path"],
                            placeholder=r"C:\Users\Hoang\dev\projects\ten-do-an",
                        )
                        if st.form_submit_button("Lưu đường dẫn"):
                            try:
                                project_wiki_service.save_project_root_path(selected_ws_id, new_root)
                                st.success("Đã lưu đường dẫn thư mục dự án.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

                if wiki_ctx["root_path"]:
                    if wiki_ctx["message"]:
                        render_callout(wiki_ctx["message"], variant="muted")

                    wiki_mode = st.radio(
                        "Chế độ xem Wiki:",
                        options=["👁️ Đọc Markdown", "✏️ Chỉnh sửa trực tiếp"],
                        horizontal=True,
                        key=f"wiki_mode_{selected_ws_id}",
                    )

                    if wiki_mode == "👁️ Đọc Markdown":
                        if wiki_ctx["content"].strip():
                            with st.container(border=True):
                                st.markdown('<div class="note-reader">', unsafe_allow_html=True)
                                st.markdown(wiki_ctx["content"])
                                st.markdown("</div>", unsafe_allow_html=True)
                        else:
                            render_callout("File `PROJECT_CONTEXT.md` đang trống. Chuyển sang **✏️ Chỉnh sửa trực tiếp** để viết nội dung.", variant="muted")
                    else:
                        edited_md = st.text_area(
                            "Nội dung PROJECT_CONTEXT.md:",
                            value=wiki_ctx["content"],
                            height=380,
                            key=f"wiki_editor_{selected_ws_id}",
                        )
                        if st.button("💾 Lưu PROJECT_CONTEXT.md", type="primary", key=f"save_wiki_{selected_ws_id}"):
                            try:
                                saved_path = project_wiki_service.save_project_context(selected_ws_id, edited_md)
                                st.success(f"Đã ghi trực tiếp vào `{saved_path}`.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

    # --- CHE DO TRANG CHU TONG QUAN ---
    else:
        st.session_state["selected_workspace_id"] = None
        render_page_header(
            breadcrumb="AI Workbench / Tổng quan",
            title=f"{_greeting_by_hour(now_dt.hour)}, Hoàng",
            subtitle="Theo dõi các workspace học tập, đồ án lập trình và lịch Google Calendar tại một nơi.",
        )

        if inbox_files:
            render_callout(
                f"📥 Bạn có <b>{len(inbox_files)} báo cáo Handoff</b> đang chờ nhập trong inbox. "
                "Mở mục <b>Công việc & Handoff</b> ở cột trái để nhập vào SQLite trong 1 chạm.",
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
                st.markdown('<div class="notion-section-title">Workspaces</div>', unsafe_allow_html=True)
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
                btn_label = "✕ Đóng" if st.session_state["show_add_workspace"] else "➕ Thêm Workspace"
                if st.button(btn_label, key="toggle_add_ws", use_container_width=True):
                    st.session_state["show_add_workspace"] = not st.session_state["show_add_workspace"]
                    st.rerun()
        else:
            ws_head_left, ws_head_right = st.columns([4, 1.35])
            with ws_head_left:
                st.markdown('<div class="notion-section-title">Workspaces</div>', unsafe_allow_html=True)
            with ws_head_right:
                btn_label = "✕ Đóng" if st.session_state["show_add_workspace"] else "➕ Thêm Workspace"
                if st.button(btn_label, key="toggle_add_ws", use_container_width=True):
                    st.session_state["show_add_workspace"] = not st.session_state["show_add_workspace"]
                    st.rerun()

        if st.session_state["show_add_workspace"]:
            with st.container(border=True):
                st.markdown("**Tạo Workspace mới**")
                with st.form("create_workspace_form", clear_on_submit=True):
                    wc1, wc2 = st.columns([2, 1])
                    new_ws_name = wc1.text_input(
                        "Tên Đồ án hoặc Môn học *",
                        placeholder="Ví dụ: Thiết bị và Mạch điện tử",
                    )
                    new_ws_type = wc2.selectbox(
                        "Phân loại",
                        options=["subject", "project"],
                        format_func=lambda x: "📚 Môn học" if x == "subject" else "💻 Đồ án",
                    )
                    wc3, wc4 = st.columns(2)
                    new_course_code = wc3.text_input("Mã môn (nếu là Môn học)", placeholder="Ví dụ: CE124")
                    new_semester = wc4.text_input("Học kỳ (tùy chọn)", placeholder="Ví dụ: HK1 2026-2027")

                    preview_id = (
                        workspace_admin_service.slugify_workspace_id(new_ws_name, new_ws_type)
                        if new_ws_name.strip()
                        else ""
                    )
                    if preview_id:
                        st.caption(f"Mã hệ thống tự sinh: `{preview_id}`")

                    sub_c1, _ = st.columns([1.2, 4])
                    if sub_c1.form_submit_button("Tạo ngay", type="primary", use_container_width=True):
                        try:
                            created = workspace_admin_service.create_workspace(
                                name=new_ws_name,
                                ws_type=new_ws_type,
                                course_code=new_course_code,
                                semester=new_semester,
                            )
                            st.session_state["show_add_workspace"] = False
                            st.success(f"Đã tạo workspace `{created['name']}`.")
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
                if st.button("Mở chi tiết →", key=f"open_ws_{ws_id}", use_container_width=True):
                    st.session_state["selected_workspace_id"] = ws_id
                    st.rerun()

        st.markdown('<div class="notion-section-title">Ưu tiên trong tuần</div>', unsafe_allow_html=True)
        c_left, c_right = st.columns(2, gap="medium")

        with c_left:
            st.markdown("**⏰ Deadline trong 7 ngày tới**")
            upcoming = task_service.get_upcoming_tasks(days=7)
            if upcoming:
                _render_deadline_rows(upcoming, ws_name_map, prefix="up")
            else:
                render_callout("Không có deadline nào trong 7 ngày tới.", variant="muted")

        with c_right:
            st.markdown("**🚨 Công việc quá hạn**")
            overdue = task_service.get_overdue_tasks()
            if overdue:
                _render_deadline_rows(overdue, ws_name_map, prefix="ov")
            else:
                render_callout("Tuyệt vời — không có công việc nào quá hạn.", variant="muted")

# ==============================================================================
# PAGE 2: CHAT AI AGENTS (LUU LICH SU SQLITE + GOI Y NHANH)
# ==============================================================================
elif active_page == "chat":
    render_page_header(
        breadcrumb="AI Workbench / Chat AI Agents",
        title="Trò chuyện với AI Agents",
        subtitle="Lịch sử hội thoại được lưu bền vững trong SQLite; bạn có thể điều khiển mọi thao tác ngay bằng câu chữ.",
    )

    selected_agent = st.selectbox(
        "Chọn Agent:",
        options=list(AGENT_REGISTRY.keys()),
        format_func=lambda k: AGENT_REGISTRY[k]["label"],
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
        picked_sid = st.selectbox(
            "Lịch sử phiên chat:",
            options=session_ids,
            index=session_ids.index(current_sid),
            format_func=lambda sid: (
                f"{session_map[sid]['title']}  "
                f"({_fmt_dt(session_map[sid]['updated_at'])[5:]})"
            ),
            label_visibility="collapsed",
            key=f"chat_session_picker_{selected_agent}",
        )
        if picked_sid != current_sid:
            st.session_state["active_chat_sessions"][selected_agent] = picked_sid
            st.rerun()

    with s_col2:
        if st.button("➕ Phiên mới", key=f"new_chat_{selected_agent}", use_container_width=True):
            new_s = chat_service.create_chat_session(selected_agent)
            st.session_state["active_chat_sessions"][selected_agent] = new_s["id"]
            st.rerun()

    with s_col3:
        if st.button("🗑️ Xóa phiên", key=f"del_chat_{selected_agent}", use_container_width=True):
            chat_service.delete_chat_session(current_sid)
            st.session_state["active_chat_sessions"].pop(selected_agent, None)
            st.rerun()

    st.divider()

    messages = chat_service.get_chat_messages(current_sid)

    if not messages:
        st.caption("Gợi ý câu lệnh nhanh (bấm để gửi ngay):")
        q_cols = st.columns(len(QUICK_PROMPTS[selected_agent]))
        for idx, (q_col, q_text) in enumerate(zip(q_cols, QUICK_PROMPTS[selected_agent])):
            if q_col.button(q_text, key=f"qp_{selected_agent}_{idx}", use_container_width=True):
                st.session_state["pending_chat_prompt"] = q_text
                st.rerun()

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            tools_used = msg.get("tools_used") or []
            if tools_used:
                with st.expander(f"🛠️ Đã gọi {len(tools_used)} công cụ", expanded=False):
                    st.code(", ".join(tools_used), language="text")

    typed_prompt = st.chat_input(f"Nhập yêu cầu gửi tới {selected_agent}...")
    pending_prompt = st.session_state.pop("pending_chat_prompt", None)
    active_prompt = typed_prompt or pending_prompt

    if active_prompt:
        prior_msgs = list(messages)
        chat_service.append_chat_message(current_sid, "user", active_prompt)

        with st.chat_message("user"):
            st.markdown(active_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Đang xử lý và gọi công cụ..."):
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
                    reply = f"⚠️ Lỗi khi gọi Agent: `{exc}`"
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
        breadcrumb="AI Workbench / Công việc & Handoff",
        title="Công việc & Handoff Inbox",
        subtitle="Chuyển linh hoạt giữa bảng Kanban và bảng sửa trực tiếp; nhập báo cáo JSON từ Antigravity trong 1 chạm.",
    )

    with st.expander(
        f"📥 Handoff Inbox ({len(inbox_files)} file chờ)",
        expanded=bool(inbox_files),
    ):
        if not inbox_files:
            st.caption("Hiện không có file `.json` nào trong `data/handoff/inbox/`.")
        else:
            for fname in inbox_files:
                f_col1, f_col2 = st.columns([4, 1])
                f_col1.code(fname)
                if f_col2.button(
                    "Nhập vào SQLite",
                    key=f"imp_{fname}",
                    type="primary",
                    use_container_width=True,
                ):
                    try:
                        res = handoff_service.import_project_update_file(fname)
                        st.success(
                            f"Đã nhập `{res['report_id']}` cho `{res['workspace_id']}` "
                            f"(tiến độ: {res['progress_percent']}%, tạo {len(res['created_tasks'])} task mới)."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Từ chối file `{fname}`: {exc}")

    with st.expander("➕ Thêm công việc mới", expanded=False):
        with st.form("quick_add_task_form", clear_on_submit=True):
            qc1, qc2 = st.columns([2, 1])
            new_title = qc1.text_input(
                "Tiêu đề công việc",
                placeholder="Ví dụ: Viết báo cáo giữa kỳ Smart Photobooth",
            )
            new_ws = qc2.selectbox(
                "Workspace",
                options=[w["id"] for w in workspaces],
                format_func=lambda wid: ws_name_map.get(wid, wid),
            )
            qc3, qc4, qc5 = st.columns([1, 1, 1])
            new_priority = qc3.selectbox("Ưu tiên", ["medium", "high", "urgent", "low"])
            new_deadline = qc4.text_input("Hạn chót (YYYY-MM-DD)", placeholder="2026-12-10")
            qc5.write("")
            qc5.write("")
            submitted = qc5.form_submit_button("Tạo công việc", type="primary", use_container_width=True)

            if submitted:
                if not new_title.strip():
                    st.warning("Vui lòng nhập tiêu đề công việc.")
                else:
                    try:
                        task_service.create_task(
                            workspace_id=new_ws,
                            title=new_title.strip(),
                            priority=new_priority,
                            deadline=new_deadline.strip() or None,
                        )
                        st.success(f"Đã tạo công việc cho `{ws_name_map.get(new_ws, new_ws)}`.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Không thể tạo công việc: {exc}")

    ctrl1, ctrl2, ctrl3 = st.columns([2, 2, 2])
    ws_filter = ctrl1.selectbox(
        "Workspace:",
        ["(Tất cả)"] + [w["id"] for w in workspaces],
        format_func=lambda wid: "(Tất cả)" if wid == "(Tất cả)" else ws_name_map.get(wid, wid),
    )
    priority_filter = ctrl2.selectbox("Ưu tiên:", ["(Tất cả)", "urgent", "high", "medium", "low"])
    view_mode = ctrl3.radio(
        "Chế độ xem:",
        options=["🗂️ Kanban", "📋 Bảng sửa trực tiếp"],
        horizontal=True,
    )

    all_tasks = task_service.list_tasks(
        workspace_id=None if ws_filter == "(Tất cả)" else ws_filter,
        status=None,
    )
    if priority_filter != "(Tất cả)":
        all_tasks = [t for t in all_tasks if t.get("priority") == priority_filter]

    st.write("")

    if not all_tasks:
        render_callout(
            "Chưa có công việc nào. Bấm <b>➕ Thêm công việc mới</b> ở trên hoặc nhờ Student Agent tạo giúp.",
            variant="muted",
        )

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
                    st.caption("Trống")
                for t in col_tasks:
                    with st.container(border=True):
                        ws_label = ws_name_map.get(t["workspace_id"], t["workspace_id"])
                        st.markdown(
                            f'<div class="kanban-card-title">#{t["id"]} {t["title"]}</div>'
                            f'<div>{priority_badge_html(t.get("priority", "medium"))}'
                            f'{badge_html(ws_label, "tag-ws")}</div>'
                            f'<div class="kanban-card-meta">📅 {t.get("deadline") or "Không hạn"}</div>',
                            unsafe_allow_html=True,
                        )
                        st.write("")
                        if st_key == "todo":
                            b1, b2 = st.columns(2)
                            if b1.button("▶ Làm", key=f"kb_prog_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="in_progress")
                                st.rerun()
                            if b2.button("✔️ Xong", key=f"kb_done_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="done")
                                st.rerun()
                        elif st_key in ("in_progress", "blocked"):
                            if st.button("✔️ Hoàn thành", key=f"kb_fin_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="done")
                                st.rerun()
                        else:
                            if st.button("↩️ Mở lại", key=f"kb_reopen_{t['id']}", use_container_width=True):
                                update_task_from_ui(t["workspace_id"], t["id"], status="todo")
                                st.rerun()

    else:
        st.caption(
            "Nhấp đúp vào ô **Tiêu đề**, **Ưu tiên**, **Trạng thái** hoặc **Hạn chót** để sửa trực tiếp, rồi bấm **💾 Lưu thay đổi bảng**."
        )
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
                "title": st.column_config.TextColumn("Tiêu đề", width="large", required=True),
                "priority": st.column_config.SelectboxColumn(
                    "Ưu tiên", options=["low", "medium", "high", "urgent"], required=True
                ),
                "status": st.column_config.SelectboxColumn(
                    "Trạng thái", options=list(STATUS_LABELS.keys()), required=True
                ),
                "deadline": st.column_config.TextColumn("Hạn chót (YYYY-MM-DD)"),
            },
            key="tasks_inline_editor",
        )

        if st.button("💾 Lưu thay đổi bảng", type="primary"):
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
                st.success(f"Đã lưu {changed_count} thay đổi vào SQLite.")
                st.rerun()
            else:
                st.info("Chưa có ô nào thay đổi.")

# ==============================================================================
# PAGE 4: LICH HOC & GOOGLE CALENDAR (7 / 14 / 30 NGAY)
# ==============================================================================
elif active_page == "schedule":
    render_page_header(
        breadcrumb="AI Workbench / Lịch học & Calendar",
        title="Lịch học & Google Calendar",
        subtitle="Tổng hợp lịch tự học từ Workbench và thời khóa biểu thực tế trên Google Calendar.",
    )

    sc_c1, sc_c2 = st.columns([2, 2])
    with sc_c1:
        days_range = st.radio(
            "Khoảng thời gian hiển thị:",
            options=[7, 14, 30],
            format_func=lambda d: f"{d} ngày tới",
            horizontal=True,
        )
    with sc_c2:
        st.write("")
        include_google = st.checkbox(
            "Gộp thêm sự kiện từ Google Calendar",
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
                        "Nguồn": "Google Calendar" if b.get("source") == "google_calendar" else "Workbench",
                        "Phân loại": (
                            ws_name_map.get(b["workspace_id"], b["workspace_id"])
                            if b.get("workspace_id")
                            else "Lịch trường / Cá nhân"
                        ),
                        "Tiêu đề": b["title"],
                        "Bắt đầu": _fmt_dt(b["start_time"]),
                        "Kết thúc": _fmt_dt(b["end_time"]),
                        "Trạng thái": b.get("sync_status", "synced"),
                    }
                    for b in blocks
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            render_callout(
                f"Chưa có lịch học nào trong {days_range} ngày tới. Mở mục <b>Chat AI Agents</b> để nhờ Student Agent xếp lịch.",
                variant="muted",
            )
    except Exception as exc:
        st.error(f"Không thể tải lịch học: {exc}")

# ==============================================================================
# PAGE 5: MON HOC CHUYEN NGANH (UPLOAD + XOA FILE + FORMAT TIEN DO CHUONG)
# ==============================================================================
elif active_page == "subject":
    render_page_header(
        breadcrumb="AI Workbench / Môn học (Subject)",
        title="Không gian Môn học chuyên ngành",
        subtitle="Tải slide/giáo trình PDF lên trực tiếp, theo dõi tiến độ chương và đọc ghi chú ôn tập.",
    )

    subject_workspaces = [w for w in workspaces if w["type"] == "subject"]
    if not subject_workspaces:
        render_callout(
            "Chưa có Môn học nào. Quay lại <b>Tổng quan</b> và bấm <b>➕ Thêm Workspace</b> để tạo môn học mới.",
            variant="muted",
        )
    else:
        sub_id = st.selectbox(
            "Chọn môn học:",
            options=[w["id"] for w in subject_workspaces],
            format_func=lambda wid: ws_name_map.get(wid, wid),
        )
        ctx = subject_service.get_subject_context(sub_id)
        prof = ctx["profile"]

        render_callout(
            f"<b>Môn:</b> {prof.get('subject_name', ws_name_map.get(sub_id, sub_id))}  ·  "
            f"<b>Mã môn:</b> <code>{prof.get('course_code') or 'Chưa đặt'}</code>  ·  "
            f"<b>Học kỳ:</b> <code>{prof.get('semester') or 'Chưa đặt'}</code>  ·  "
            f"<b>Mã hệ thống:</b> <code>{sub_id}</code>"
        )

        sc1, sc2 = st.columns([1.05, 1.15], gap="medium")
        with sc1:
            st.markdown('<div class="notion-section-title">Tài liệu nguồn (PDF / MD / TXT)</div>', unsafe_allow_html=True)
            uploaded_files = st.file_uploader(
                "Kéo thả hoặc chọn slide, giáo trình để nạp cho Subject Agent:",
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
                        st.error(f"Lỗi lưu {uf.name}: {exc}")
                if saved_names:
                    st.session_state["uploader_nonce"] += 1
                    st.success(f"Đã tải lên {len(saved_names)} tài liệu: {', '.join(saved_names)}")
                    st.rerun()

            docs = subject_service.list_source_documents(sub_id)
            if docs:
                for doc in docs:
                    dc1, dc2 = st.columns([5, 1])
                    dc1.markdown(f"📄 `{doc['filename']}` · *{doc['size_kb']} KB*")
                    if dc2.button("🗑️", key=f"del_src_{sub_id}_{doc['filename']}", help="Xóa tài liệu này"):
                        workspace_admin_service.delete_subject_file(sub_id, "sources", doc["filename"])
                        st.rerun()
            else:
                render_callout("Chưa có tài liệu nguồn nào. Hãy tải file PDF/MD lên ở khung phía trên.", variant="muted")

        with sc2:
            st.markdown('<div class="notion-section-title">Tiến độ từng chương</div>', unsafe_allow_html=True)
            progress_rows = ctx["study_progress"]
            if progress_rows:
                formatted_progress = [
                    {
                        "Chương": r.get("chapter_code") or "—",
                        "Tiêu đề": r.get("chapter_title") or "—",
                        "Mức độ": MASTERY_LABELS.get(r.get("mastery_status", ""), r.get("mastery_status") or "—"),
                        "Điểm cần lưu ý": r.get("weak_points") or "—",
                        "Cập nhật": _fmt_dt(r.get("last_studied_at") or r.get("updated_at")),
                    }
                    for r in progress_rows
                ]
                st.dataframe(formatted_progress, use_container_width=True, hide_index=True)

                del_p1, del_p2 = st.columns([3.5, 1.5])
                ch_to_del = del_p1.selectbox(
                    "Chọn chương cần xóa:",
                    options=[r["chapter_code"] for r in progress_rows],
                    format_func=lambda code: next(
                        f"{r['chapter_code']} — {r.get('chapter_title', '')}"
                        for r in progress_rows
                        if r["chapter_code"] == code
                    ),
                    label_visibility="collapsed",
                    key=f"sel_del_ch_{sub_id}",
                )
                if del_p2.button("🗑️ Xóa chương", key=f"btn_del_ch_{sub_id}", use_container_width=True):
                    workspace_admin_service.delete_study_progress_chapter(sub_id, ch_to_del)
                    st.rerun()
            else:
                render_callout(
                    "Chưa có dữ liệu tiến độ. Khi học xong 1 chương, hãy nhờ <b>Subject Agent</b> ghi nhận tiến độ.",
                    variant="muted",
                )

        st.markdown('<div class="notion-section-title">Ghi chú ôn tập đã xác nhận</div>', unsafe_allow_html=True)
        notes = ctx["confirmed_notes_index"]
        if notes:
            nc1, nc2 = st.columns([5, 1])
            selected_note = nc1.selectbox("Chọn ghi chú:", notes, label_visibility="collapsed")
            if nc2.button("🗑️ Xóa ghi chú", key=f"del_note_{sub_id}_{selected_note}", use_container_width=True):
                workspace_admin_service.delete_subject_file(sub_id, "confirmed_notes", selected_note)
                st.rerun()

            note_data = subject_service.read_confirmed_note(sub_id, selected_note)
            with st.container(border=True):
                st.markdown('<div class="note-reader">', unsafe_allow_html=True)
                st.markdown(note_data["content"])
                st.markdown("</div>", unsafe_allow_html=True)
        else:
            render_callout(
                "Chưa có ghi chú nào được xác nhận. Khi ôn bài với <b>Subject Agent</b>, bạn có thể bảo Agent lưu bản tóm tắt chuẩn vào đây.",
                variant="muted",
            )