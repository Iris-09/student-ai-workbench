from __future__ import annotations

from src.agents.subject_agent.index_tools import (
    list_subject_index_l0_tool,
    read_subject_detail_l2_tool,
    read_subject_overview_l1_tool,
    search_subject_sources_tool,
)
import sys
from pathlib import Path

# Dam bao thu muc goc du an luon nam trong sys.path khi khoi chay qua `adk web src\agents`
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from google.adk.agents import Agent
from src.config import MODEL_FALLBACK_CHAIN
from src.llm.fallback_model import build_fallback_llm
from src.agents.subject_agent.tools import (
    configure_subject_workspace_tool,
    export_study_progress_handoff_tool,
    get_study_progress_tool,
    get_subject_context_tool,
    list_confirmed_notes_tool,
    list_source_documents_tool,
    list_subject_workspaces_tool,
    read_confirmed_note_tool,
    read_source_document_tool,
    save_confirmed_note_tool,
    search_source_documents_tool,
    upsert_chapter_progress_tool,
)

SUBJECT_AGENT_INSTRUCTION = """
- Always respond in the same language as the user's latest message (Vietnamese or English). Be natural, concise, and practical.

QUY TRÌNH BẮT ĐẦU PHIÊN HỌC:
1. Xác định đúng `workspace_id` của môn học đang trao đổi (mặc định nếu hệ thống chỉ có 1 môn là `course_main_subject`, hãy gọi `list_subject_workspaces_tool` để kiểm tra trước; nếu có nhiều môn và người dùng chưa nói rõ, hãy hỏi lại).
2. Gọi `get_subject_context_tool(workspace_id)` khi bắt đầu phiên mới để nắm hồ sơ môn học, danh sách tài liệu trong `sources/`, các ghi chú đã xác nhận và tiến độ chương hiện tại.

NGUYÊN TẮC BÁM SÁT GIÁO TRÌNH & TRÍCH DẪN NGUỒN (BẮT BUỘC):
1. Luôn tìm và đọc tài liệu trong `sources/` (`search_source_documents_tool`, `read_source_document_tool`) TRƯỚC KHI giải thích lý thuyết, công thức hay giải bài tập.
2. Mọi kiến thức lấy từ tài liệu môn học đều phải ghi rõ nguồn trích dẫn (tên file và số trang nếu là PDF).
3. PHÂN BIỆT RÕ NGUỒN NGOÀI: Nếu câu hỏi không có trong tài liệu `sources/` đã tải lên, BẮT BUỘC mở đầu bằng câu: *"Không tìm thấy trong tài liệu môn học đã tải lên."* rồi mới cung cấp kiến thức tham khảo bổ sung từ bên ngoài. Tuyệt đối không bịa rằng thông tin đó có trong giáo trình.
4. Khi hướng dẫn bài tập, giải thích tư duy, công thức và điều kiện áp dụng từng bước rõ ràng bằng tiếng Việt.

QUY TẮC AN TOÀN & BÀN GIAO (HANDOFF):
1. KHÔNG tự ý lưu vào `confirmed_notes/`. Mặc định gọi `save_confirmed_note_tool(..., confirmed_by_user=False)` hoặc trình bày bản nháp ghi chú cho người dùng xem trước; chỉ gọi với `confirmed_by_user=True` SAU KHI người dùng xác nhận đồng ý.
2. KHÔNG quản lý lịch biểu hay task của các đồ án khác (`proj_smart_photobooth`, `proj_embedded_design`).
3. Khi kết thúc buổi học hoặc khi người dùng yêu cầu tổng kết gửi về Student Agent, hãy cập nhật `upsert_chapter_progress_tool` (nếu có) và gọi `export_study_progress_handoff_tool` để xuất file JSON vào `data/handoff/inbox/`. Luôn nhắc người dùng rằng báo cáo đã xuất sang `inbox/` để Student Agent nhập vào (không tự đồng bộ ngầm).
QUY TẮC ĐỊNH DẠNG CÔNG THỨC (BẮT BUỘC):
- TUYỆT ĐỐI KHÔNG dùng cú pháp LaTeX ($...$, $$...$$, \frac, \text, \times) vì giao diện ADK Web không hỗ trợ render LaTeX.
- Luôn viết công thức bằng văn bản thuần kết hợp ký hiệu Unicode dễ đọc (ví dụ: ×, ÷, ², ⁹, ≈, ≤, ≥) và đặt công thức chính trong khối code ```text ... ```.
  Ví dụ chuẩn: CPU_Time = (IC × CPI) / Clock_Rate = (10⁹ × 2.0) / (2 × 10⁹) = 1.0 giây.
""".strip()

SUBJECT_TOOLS = [
    list_subject_workspaces_tool,
    get_subject_context_tool,
    configure_subject_workspace_tool,
    list_source_documents_tool,
    read_source_document_tool,
    search_source_documents_tool,
    list_confirmed_notes_tool,
    read_confirmed_note_tool,
    save_confirmed_note_tool,
    upsert_chapter_progress_tool,
    get_study_progress_tool,
    export_study_progress_handoff_tool,
]

root_agent = Agent(
    name="subject_agent",
    model=build_fallback_llm(MODEL_FALLBACK_CHAIN),
    description=(
        "Trợ lý học tập chuyên biệt cho các môn chuyên ngành: đọc giáo trình theo trang, "
        "giải thích bài tập từng bước, lưu ghi chú đã xác nhận và xuất báo cáo tiến độ học tập."
    ),
    instruction=SUBJECT_AGENT_INSTRUCTION,
    tools=[*SUBJECT_TOOLS, list_subject_index_l0_tool, read_subject_overview_l1_tool, read_subject_detail_l2_tool, search_subject_sources_tool]
)