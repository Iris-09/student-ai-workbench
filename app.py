from __future__ import annotations

from datetime import datetime, timedelta

import streamlit as st

from src.config import APP_TZ, MODEL_FALLBACK_CHAIN, STUDENT_AGENT_MODEL
from src.db.migrate import run_migrations
from src.handoff import handoff_service
from src.services import calendar_service, subject_service, task_service, workspace_service
from src.ui.agent_runner import AGENT_REGISTRY, WorkbenchAgentClient

st.set_page_config(
    page_title="Personal Student AI Workbench",
    page_icon="🎓",
    layout="wide",
)

# Dam bao DB luon san sang khi mo Dashboard
run_migrations()


def _init_chat_state() -> None:
    if "agent_clients" not in st.session_state:
        st.session_state["agent_clients"] = {}
    if "chat_histories" not in st.session_state:
        st.session_state["chat_histories"] = {
            "student_agent": [],
            "subject_agent": [],
        }


def _get_client(agent_key: str) -> WorkbenchAgentClient:
    clients = st.session_state["agent_clients"]
    if agent_key not in clients:
        clients[agent_key] = WorkbenchAgentClient(agent_key)
    return clients[agent_key]


_init_chat_state()

# ==============================================================================
# SIDEBAR: TRANG THAI HE THONG
# ==============================================================================
with st.sidebar:
    st.title("🎓 AI Workbench")
    now_dt = datetime.now(APP_TZ)
    st.caption(f"Giờ hệ thống: **{now_dt.strftime('%H:%M — %d/%m/%Y')}** (UTC+7)")

    st.divider()
    st.subheader("Cấu hình Model")
    st.markdown(f"- **Student Agent:** `{STUDENT_AGENT_MODEL}`")
    st.markdown(f"- **Subject Agent:** `{' → '.join(MODEL_FALLBACK_CHAIN)}`")

    cal_status = calendar_service.get_calendar_connection_status()
    st.divider()
    st.subheader("Kết nối Google Calendar")
    if cal_status["google_credentials_found"] and cal_status["google_token_authorized"]:
        st.success("Đã kết nối (OAuth2 Ready)")
    elif cal_status["google_credentials_found"]:
        st.warning("Có credentials.json — chưa cấp token")
    else:
        st.info("Chế độ Local SQLite")

    inbox_files = handoff_service.list_inbox_files()
    st.divider()
    st.subheader("Handoff Inbox")
    if inbox_files:
        st.warning(f"Có **{len(inbox_files)}** báo cáo đang chờ nhập!")
    else:
        st.caption("Inbox trống (0 file chờ).")

    if st.button("🔄 Làm mới dữ liệu", use_container_width=True):
        st.rerun()

# ==============================================================================
# MAIN TABS
# ==============================================================================
tab_overview, tab_chat, tab_tasks, tab_schedule, tab_subject = st.tabs(
    [
        "📊 Tổng quan",
        "💬 Chat AI Agents",
        "✅ Công việc & Handoff",
        "📅 Lịch học & Calendar",
        "📚 Môn học (Subject)",
    ]
)

# ------------------------------------------------------------------------------
# TAB 1: TONG QUAN 3 WORKSPACE
# ------------------------------------------------------------------------------
with tab_overview:
    st.header("Tổng quan Personal Student AI Workbench")

    overview = workspace_service.get_all_workspaces_overview()
    cols = st.columns(max(len(overview), 1))
    for col, ws in zip(cols, overview):
        with col:
            with st.container(border=True):
                ws_id = ws.get("workspace_id") or ws.get("id") or "unknown"
                ws_name = ws.get("name") or ws_id
                ws_type = ws.get("type") or ws.get("workspace_type") or "workspace"

                st.subheader(ws_name)
                st.caption(f"`{ws_id}` • Loại: `{ws_type}`")

                progress = ws.get("progress_percent")
                if progress is not None:
                    st.progress(progress / 100.0, text=f"Tiến độ: {progress}%")
                else:
                    st.progress(0.0, text="Tiến độ: Chưa cập nhật")

                open_count = ws.get(
                    "open_tasks",
                    ws.get("pending_tasks", ws.get("todo_tasks", 0)),
                )
                overdue_count = ws.get("overdue_tasks", 0)

                m1, m2 = st.columns(2)
                m1.metric("Task đang mở", open_count)
                m2.metric("Quá hạn", overdue_count)

                nearest = ws.get("nearest_deadline") or ws.get("next_deadline") or "Không có"
                st.caption(f"Deadline gần nhất: **{nearest}**")

    st.divider()
    c_left, c_right = st.columns(2)

    with c_left:
        st.subheader("⏰ Deadline trong 7 ngày tới")
        upcoming = task_service.get_upcoming_tasks(days=7)
        if upcoming:
            st.dataframe(
                [
                    {
                        "ID": f"#{t['id']}",
                        "Workspace": t["workspace_id"],
                        "Công việc": t["title"],
                        "Ưu tiên": t["priority"],
                        "Hạn chót": t["deadline"],
                    }
                    for t in upcoming
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Không có deadline nào trong 7 ngày tới.")

    with c_right:
        st.subheader("🚨 Công việc quá hạn")
        overdue = task_service.get_overdue_tasks()
        if overdue:
            st.dataframe(
                [
                    {
                        "ID": f"#{t['id']}",
                        "Workspace": t["workspace_id"],
                        "Công việc": t["title"],
                        "Ưu tiên": t["priority"],
                        "Hạn chót": t["deadline"],
                    }
                    for t in overdue
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.success("Tuyệt vời! Không có công việc nào quá hạn.")

# ------------------------------------------------------------------------------
# TAB 2: CHAT TRUC TIEP VOI STUDENT AGENT & SUBJECT AGENT
# ------------------------------------------------------------------------------
with tab_chat:
    st.header("Trò chuyện với AI Agents")

    top_c1, top_c2 = st.columns([3, 1])
    with top_c1:
        selected_agent = st.selectbox(
            "Chọn Agent làm việc:",
            options=list(AGENT_REGISTRY.keys()),
            format_func=lambda k: AGENT_REGISTRY[k]["label"],
        )
    with top_c2:
        st.write("")
        st.write("")
        if st.button("➕ Phiên chat mới", use_container_width=True):
            client = _get_client(selected_agent)
            client.reset_session()
            st.session_state["chat_histories"][selected_agent] = []
            st.rerun()

    history = st.session_state["chat_histories"][selected_agent]
    for msg in history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("tools_used"):
                st.caption(f"🛠️ Tools đã gọi: `{', '.join(msg['tools_used'])}`")

    prompt = st.chat_input(
        f"Nhập yêu cầu gửi tới {selected_agent}..."
    )
    if prompt:
        history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Đang xử lý và gọi công cụ..."):
                try:
                    client = _get_client(selected_agent)
                    result = client.send_message(prompt)
                    reply = result["reply"]
                    tools_used = result["tools_used"]
                except Exception as exc:
                    reply = f"⚠️ Lỗi khi gọi Agent: `{exc}`"
                    tools_used = []

            st.markdown(reply)
            if tools_used:
                st.caption(f"🛠️ Tools đã gọi: `{', '.join(tools_used)}`")

        history.append(
            {"role": "assistant", "content": reply, "tools_used": tools_used}
        )

# ------------------------------------------------------------------------------
# TAB 3: CONG VIEC & NHAP HANDOFF INBOX 1 CHAM
# ------------------------------------------------------------------------------
with tab_tasks:
    st.header("Quản lý Công việc & Handoff Inbox")

    with st.expander("📥 Handoff Inbox (Nhập báo cáo từ Coding Agent / Subject Agent)", expanded=bool(inbox_files)):
        if not inbox_files:
            st.caption("Hiện không có file `.json` nào trong `data/handoff/inbox/`.")
        else:
            for fname in inbox_files:
                f_col1, f_col2 = st.columns([4, 1])
                f_col1.code(fname)
                if f_col2.button("Nhập vào SQLite", key=f"imp_{fname}", use_container_width=True):
                    try:
                        res = handoff_service.import_project_update_file(fname)
                        st.success(
                            f"Đã nhập `{res['report_id']}` cho `{res['workspace_id']}` "
                            f"(tiến độ: {res['progress_percent']}%, tạo {len(res['created_tasks'])} task mới)."
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Từ chối file `{fname}`: {exc}")

    st.divider()
    workspaces = workspace_service.list_workspaces()
    ws_options = ["(Tất cả)"] + [w["id"] for w in workspaces]

    f1, f2 = st.columns(2)
    ws_filter = f1.selectbox("Lọc theo Workspace:", ws_options)
    status_filter = f2.selectbox(
        "Lọc theo Trạng thái:", ["(Tất cả)", "todo", "in_progress", "done", "blocked"]
    )

    tasks = task_service.list_tasks(
        workspace_id=None if ws_filter == "(Tất cả)" else ws_filter,
        status=None if status_filter == "(Tất cả)" else status_filter,
    )

    if not tasks:
        st.info("Chưa có công việc nào khớp bộ lọc.")
    else:
        for t in tasks:
            with st.container(border=True):
                tc1, tc2, tc3 = st.columns([5, 2, 1])
                tc1.markdown(
                    f"**#{t['id']} — {t['title']}**  \n"
                    f"`{t['workspace_id']}` • Ưu tiên: `{t['priority']}` • Trạng thái: `{t['status']}`"
                )
                tc2.caption(f"Deadline: **{t['deadline'] or 'Không có'}**")
                if t["status"] != "done":
                    if tc3.button("✔️ Xong", key=f"done_{t['id']}", use_container_width=True):
                        task_service.complete_task(t["workspace_id"], t["id"])
                        st.rerun()
                else:
                    tc3.caption("Đã xong")

# ------------------------------------------------------------------------------
# TAB 4: LICH HOC & GOOGLE CALENDAR
# ------------------------------------------------------------------------------
with tab_schedule:
    st.header("Lịch học 7 ngày tới")
    include_google = st.checkbox(
        "Gộp thêm sự kiện từ Google Calendar",
        value=bool(cal_status["google_token_authorized"]),
        disabled=not cal_status["google_token_authorized"],
    )

    today_str = now_dt.strftime("%Y-%m-%d")
    next_week_str = (now_dt + timedelta(days=7)).strftime("%Y-%m-%d")

    try:
        blocks = calendar_service.list_schedule_blocks(
            start_date=today_str,
            end_date=next_week_str,
            include_google=include_google,
        )
        if blocks:
            st.dataframe(
                [
                    {
                        "Nguồn": b.get("source", ""),
                        "Workspace": b.get("workspace_id", "Google Calendar"),
                        "Tiêu đề": b["title"],
                        "Bắt đầu": b["start_time"],
                        "Kết thúc": b["end_time"],
                        "Đồng bộ": b.get("sync_status", "google"),
                    }
                    for b in blocks
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Chưa có lịch học nào trong 7 ngày tới. Hãy nhờ Student Agent xếp lịch ở tab Chat!")
    except Exception as exc:
        st.error(f"Không thể tải lịch học: {exc}")

# ------------------------------------------------------------------------------
# TAB 5: SUBJECT WORKSPACE (MON HOC CHUYEN NGANH)
# ------------------------------------------------------------------------------
with tab_subject:
    st.header("Không gian Môn học chuyên ngành")
    subject_workspaces = [w for w in workspaces if w["type"] == "subject"]

    if not subject_workspaces:
        st.info("Chưa có Subject Workspace nào.")
    else:
        sub_id = st.selectbox(
            "Chọn môn học:",
            options=[w["id"] for w in subject_workspaces],
            format_func=lambda wid: next(w["name"] for w in subject_workspaces if w["id"] == wid),
        )
        ctx = subject_service.get_subject_context(sub_id)
        prof = ctx["profile"]

        st.markdown(
            f"**Tên môn:** {prof.get('subject_name', sub_id)} | "
            f"**Mã môn:** `{prof.get('course_code') or 'Chưa đặt'}` | "
            f"**Học kỳ:** `{prof.get('semester') or 'Chưa đặt'}`"
        )

        sc1, sc2 = st.columns(2)
        with sc1:
            st.subheader("📄 Tài liệu nguồn (`sources/`)")
            docs = subject_service.list_source_documents(sub_id)
            if docs:
                st.dataframe(docs, use_container_width=True, hide_index=True)
            else:
                st.caption(f"Chưa có tài liệu. Hãy chép file PDF/MD vào `workspaces/{sub_id}/sources/`.")

        with sc2:
            st.subheader("📝 Ghi chú đã xác nhận (`confirmed_notes/`)")
            notes = ctx["confirmed_notes_index"]
            if notes:
                selected_note = st.selectbox("Xem nội dung ghi chú:", notes)
                note_data = subject_service.read_confirmed_note(sub_id, selected_note)
                st.markdown(note_data["content"])
            else:
                st.caption("Chưa có ghi chú nào được xác nhận.")

        st.divider()
        st.subheader("📈 Tiến độ từng chương (`study_progress`)")
        progress_rows = ctx["study_progress"]
        if progress_rows:
            st.dataframe(progress_rows, use_container_width=True, hide_index=True)
        else:
            st.caption("Chưa ghi nhận tiến độ chương nào.")