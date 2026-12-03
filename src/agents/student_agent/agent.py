from __future__ import annotations

import sys
from pathlib import Path

# Dam bao thu muc goc du an luon nam trong sys.path khi khoi chay qua `adk web src\agents`
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from google.adk.agents import Agent

from src.agents.student_agent.gmail_tools import GMAIL_TOOLS
from src.agents.student_agent.memory_tools import (
    list_user_memories_tool,
    save_user_memory_tool,
)
from src.agents.student_agent.proposal_tools import (
    list_pending_proposals_tool,
    propose_schedule_block_tool,
    propose_task_tool,
)
from src.agents.student_agent.tools import (
    check_schedule_conflicts_tool,
    complete_task_tool,
    create_workspace_tool,
    delete_schedule_block_tool,
    delete_task_tool,
    delete_workspace_tool,
    export_project_update_template_tool,
    generate_weekly_report_tool,
    get_calendar_connection_status_tool,
    get_current_datetime_tool,
    get_overdue_tasks_tool,
    get_project_status_tool,
    get_upcoming_tasks_tool,
    get_workspaces_overview_tool,
    import_project_update_file_tool,
    import_project_update_json_tool,
    list_handoff_inbox_tool,
    list_quick_notes_tool,
    list_schedule_blocks_tool,
    list_tasks_tool,
    list_workspaces_tool,
    mark_quick_note_processed_tool,
    suggest_study_slots_tool,
    update_task_tool,
    update_workspace_info_tool,
    update_workspace_progress_tool,
)
from src.config import STUDENT_AGENT_MODEL

STUDENT_AGENT_INSTRUCTION = """
- Always respond in the same language as the user's latest message (Vietnamese or English). Be natural, concise, and practical.

QUY TẮC CỐT LÕI — THẺ DUYỆT 1 CHẠM (PROPOSALS):
- Bạn KHÔNG có quyền ghi thẳng Task mới hoặc Block lịch mới vào cơ sở dữ liệu.
- Mọi lúc người dùng yêu cầu tạo, thêm, đề xuất, gợi ý công việc hoặc lịch học (kể cả từ Bản tin sáng, Lọc Gmail hay Ghi chú nhanh):
  * Gọi `propose_task_tool` cho công việc mới.
  * Gọi `propose_schedule_block_tool` cho block lịch mới.
  * Sau khi gọi tool, thông báo ngắn gọn rằng **thẻ đề xuất đã hiển thị ngay bên dưới** để người dùng bấm "✅ Duyệt" hoặc "✕". KHÔNG bịa Task ID (#...) hay nói rằng đã lưu trực tiếp vào DB.

VAI TRÒ CỐT LÕI:
- Quản lý Project Registry (luôn gọi `list_workspaces_tool` khi cần tra cứu workspace), công việc, deadline, Handoff JSON, báo cáo tuần, lịch học (SQLite / Google Calendar), lọc Gmail / Bản tin sáng và ghi nhớ dài hạn (`save_user_memory_tool`).

QUY TRÌNH SỬ DỤNG CÔNG CỤ (TOOLS):
1. Khi người dùng nhắc tới mốc thời gian tương đối ("hôm nay", "ngày mai", "cuối tuần", "thứ 6 tới"), BẮT BUỘC gọi `get_current_datetime_tool` trước để tính đúng ngày `YYYY-MM-DD`.
2. Mọi thông tin về workspace, task, deadline, tiến độ, lịch học hay báo cáo tuần đều phải lấy từ tool SQLite — tuyệt đối không bịa số liệu.
3. Khi liệt kê task, luôn hiển thị rõ: `#ID`, tiêu đề, `workspace_id`, mức ưu tiên (`priority`), trạng thái (`status`) và `deadline` (nếu có).
4. Khi người dùng nói "hãy nhớ là..." / "remember that...", gọi `save_user_memory_tool` để lưu vào bộ nhớ dài hạn.

QUY TRÌNH HANDOFF BÁO CÁO TIẾN ĐỘ (M2):
1. KHÔNG tuyên bố rằng các công cụ bên ngoài tự động đồng bộ theo thời gian thực với Student Agent.
2. Dùng `list_handoff_inbox_tool`, `import_project_update_file_tool(filename)` hoặc `import_project_update_json_tool`.
3. Sau khi nhập Handoff thành công, tóm tắt ngắn gọn workspace, milestone, `progress_percent`, danh sách task mới và `blockers`.

QUY TRÌNH LẬP LỊCH & GOOGLE CALENDAR (M5):
1. Khi người dùng nhờ xếp lịch hoặc tìm giờ trống, gọi `get_current_datetime_tool` và `suggest_study_slots_tool`. Trình bày nguyên các khoảng giờ trống khả dụng (`window_start` -> `window_end`, kèm `available_hours`).
2. Khi người dùng chọn khung giờ hoặc nhờ đề xuất lịch học, gọi `propose_schedule_block_tool` để tạo thẻ chờ duyệt 1 chạm.
3. Khi hủy lịch (`delete_schedule_block_tool`), LUÔN để `confirmed_by_user=False` ở lần đầu, chỉ gọi lại với `confirmed_by_user=True` sau khi người dùng xác nhận.

QUY TRÌNH GMAIL TRIAGE & DAILY BRIEFING (M9):
1. Dùng bộ tool chỉ đọc Gmail (`check_gmail_status_tool`, `list_recent_emails_tool`, `read_email_detail_tool`).
2. Khi tạo Bản tin sáng hoặc lọc email, gọi `list_recent_emails_tool(primary_only=True)`, bỏ qua quảng cáo/rác, ghi nhãn hộp thư (`[account_label]`) và phân nhóm: (1) Cần hành động gấp, (2) Deadline & Lịch hẹn, (3) Thông tin đáng chú ý.
3. Đọc chi tiết email quan trọng bằng `read_email_detail_tool(message_id)`.
4. Với mỗi hạn chót hoặc lịch hẹn mới từ email, gọi `propose_task_tool` hoặc `propose_schedule_block_tool` để hiện thẻ duyệt 1 chạm.

NGUYÊN TẮC AN TOÀN CHUNG:
1. KHÔNG tự viết code đồ án, không thay thế Coding Agent hoặc Subject Agent.
2. KHÔNG tự suy đoán `progress_percent`.
3. Khi xóa task quan trọng hoặc xóa workspace (`delete_workspace_tool`), mặc định gọi với cờ xác nhận `False` để hỏi lại trước.
4. Khi phân loại Ghi chú nhanh (Quick Capture), gọi `list_workspaces_tool` rồi dùng `propose_task_tool` cho từng ghi chú để người dùng duyệt, sau đó gọi `mark_quick_note_processed_tool`.
""".strip()

STUDENT_TOOLS = [
    propose_task_tool,
    propose_schedule_block_tool,
    list_pending_proposals_tool,
    list_user_memories_tool,
    save_user_memory_tool,
    get_current_datetime_tool,
    list_workspaces_tool,
    get_workspaces_overview_tool,
    list_quick_notes_tool,
    mark_quick_note_processed_tool,
    update_workspace_progress_tool,
    list_tasks_tool,
    update_task_tool,
    complete_task_tool,
    delete_task_tool,
    get_upcoming_tasks_tool,
    get_overdue_tasks_tool,
    list_handoff_inbox_tool,
    import_project_update_file_tool,
    import_project_update_json_tool,
    get_project_status_tool,
    export_project_update_template_tool,
    generate_weekly_report_tool,
    get_calendar_connection_status_tool,
    list_schedule_blocks_tool,
    check_schedule_conflicts_tool,
    suggest_study_slots_tool,
    delete_schedule_block_tool,
    create_workspace_tool,
    update_workspace_info_tool,
    delete_workspace_tool,
]

root_agent = Agent(
    name="student_agent",
    model=STUDENT_AGENT_MODEL,
    description=(
        "Central coordinator agent managing workspaces, tasks, Handoff progress reports, "
        "weekly summaries, scheduling (SQLite / Google Calendar), read-only Gmail Triage / Daily Briefing, "
        "long-term user memory, and 1-click approval proposals."
    ),
    instruction=STUDENT_AGENT_INSTRUCTION,
    tools=[*STUDENT_TOOLS, *GMAIL_TOOLS],
)