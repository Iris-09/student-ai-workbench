from typing import Any, Optional

from src.db.connection import DatabaseError
from src.services import subject_service, workspace_service
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ServiceError,
    ValidationError,
    WorkspaceNotFoundError,
)


def _format_error(exc: Exception) -> dict[str, Any]:
    """Chuyen loi backend thanh phan hoi JSON co cau truc de Subject Agent xu ly an toan."""
    if isinstance(exc, ConfirmationRequiredError):
        return {"status": "confirmation_required", "message": str(exc)}
    if isinstance(exc, (WorkspaceNotFoundError, ValidationError)):
        return {"status": "validation_error", "message": str(exc)}
    if isinstance(exc, (DatabaseError, ServiceError)):
        return {"status": "error", "message": str(exc)}
    return {"status": "error", "message": f"Lỗi hệ thống không mong đợi: {exc}"}


def list_subject_workspaces_tool() -> dict[str, Any]:
    """Liệt kê tất cả các Subject Workspace (type='subject') hiện có trong Project Registry."""
    try:
        all_ws = workspace_service.list_workspaces()
        subjects = [w for w in all_ws if w.get("type") == "subject"]
        return {"status": "ok", "count": len(subjects), "data": subjects}
    except Exception as exc:
        return _format_error(exc)


def get_subject_context_tool(workspace_id: str) -> dict[str, Any]:
    """Nạp ngữ cảnh nền của một môn học: hồ sơ môn, hướng dẫn, danh sách tài liệu nguồn, ghi chú đã xác nhận và tiến độ chương.

    Args:
        workspace_id: Mã Subject Workspace (vd: 'course_main_subject').
    """
    try:
        ctx = subject_service.get_subject_context(workspace_id=workspace_id)
        return {"status": "ok", "data": ctx}
    except Exception as exc:
        return _format_error(exc)


def configure_subject_workspace_tool(
    workspace_id: str,
    subject_name: str,
    course_code: Optional[str] = None,
    semester: Optional[str] = None,
    textbooks: Optional[list[str]] = None,
    chapters: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Cấu hình hoặc đổi tên môn học, mã môn, học kỳ, giáo trình và danh sách chương cho một Subject Workspace.

    Args:
        workspace_id: Mã Subject Workspace cần cấu hình.
        subject_name: Tên môn học mới.
        course_code: Mã môn học (tùy chọn).
        semester: Học kỳ (tùy chọn).
        textbooks: Danh sách giáo trình chính (tùy chọn).
        chapters: Danh sách các chương học (tùy chọn).
    """
    try:
        profile = subject_service.configure_subject_workspace(
            workspace_id=workspace_id,
            subject_name=subject_name,
            course_code=course_code,
            semester=semester,
            textbooks=textbooks,
            chapters=chapters,
        )
        return {"status": "ok", "data": profile}
    except Exception as exc:
        return _format_error(exc)


def list_source_documents_tool(workspace_id: str) -> dict[str, Any]:
    """Liệt kê tất cả tài liệu nguồn (.pdf, .md, .txt, .csv, .json) trong thư mục sources/ của môn học.

    Args:
        workspace_id: Mã Subject Workspace.
    """
    try:
        docs = subject_service.list_source_documents(workspace_id=workspace_id)
        return {"status": "ok", "count": len(docs), "data": docs}
    except Exception as exc:
        return _format_error(exc)


def read_source_document_tool(
    workspace_id: str,
    filename: str,
    start_page: int = 1,
    end_page: Optional[int] = None,
) -> dict[str, Any]:
    """Đọc nội dung tài liệu trong thư mục sources/ của môn học.

    Với file PDF, đọc theo khoảng trang [start_page..end_page] (mặc định 5 trang/lần) kèm nhãn số trang để trích dẫn.

    Args:
        workspace_id: Mã Subject Workspace.
        filename: Tên file trong thư mục sources/ (vd: 'lecture_ch1.pdf' hoặc 'chuong1.md').
        start_page: Trang bắt đầu đọc đối với PDF (mặc định 1).
        end_page: Trang kết thúc đối với PDF (tùy chọn).
    """
    try:
        doc = subject_service.read_source_document(
            workspace_id=workspace_id,
            filename=filename,
            start_page=start_page,
            end_page=end_page,
        )
        return {"status": "ok", "data": doc}
    except Exception as exc:
        return _format_error(exc)


def search_source_documents_tool(workspace_id: str, keyword: str) -> dict[str, Any]:
    """Tìm kiếm từ khóa trong toàn bộ tài liệu sources/ của môn học để xác định file và số trang liên quan.

    Args:
        workspace_id: Mã Subject Workspace.
        keyword: Từ khóa hoặc cụm từ cần tìm.
    """
    try:
        hits = subject_service.search_source_documents(
            workspace_id=workspace_id,
            keyword=keyword,
        )
        return {"status": "ok", "count": len(hits), "data": hits}
    except Exception as exc:
        return _format_error(exc)


def list_confirmed_notes_tool(workspace_id: str) -> dict[str, Any]:
    """Liệt kê các file ghi chú kiến thức đã được người dùng xác nhận trong confirmed_notes/.

    Args:
        workspace_id: Mã Subject Workspace.
    """
    try:
        notes = subject_service.list_confirmed_notes(workspace_id=workspace_id)
        return {"status": "ok", "count": len(notes), "files": notes}
    except Exception as exc:
        return _format_error(exc)


def read_confirmed_note_tool(workspace_id: str, filename: str) -> dict[str, Any]:
    """Đọc nội dung một file ghi chú trong confirmed_notes/.

    Args:
        workspace_id: Mã Subject Workspace.
        filename: Tên file .md trong confirmed_notes/.
    """
    try:
        note = subject_service.read_confirmed_note(
            workspace_id=workspace_id,
            filename=filename,
        )
        return {"status": "ok", "data": note}
    except Exception as exc:
        return _format_error(exc)


def save_confirmed_note_tool(
    workspace_id: str,
    title: str,
    content: str,
    source_citation: str,
    confirmed_by_user: bool = False,
    filename: Optional[str] = None,
) -> dict[str, Any]:
    """Lưu ghi chú kiến thức đã xác nhận vào thư mục confirmed_notes/.

    KHÔNG tự đặt confirmed_by_user=True khi người dùng chưa xem và xác nhận đồng ý lưu.

    Args:
        workspace_id: Mã Subject Workspace.
        title: Tiêu đề ghi chú.
        content: Nội dung kiến thức chuẩn (Markdown).
        source_citation: Trích dẫn rõ nguồn (vd: 'chuong1_ly_thuyet.md' hoặc 'lecture_ch1.pdf - Trang 3').
        confirmed_by_user: Chỉ đặt True SAU KHI người dùng xác nhận đồng ý lưu.
        filename: Tên file .md tùy chọn.
    """
    try:
        saved = subject_service.save_confirmed_note(
            workspace_id=workspace_id,
            title=title,
            content=content,
            source_citation=source_citation,
            confirmed_by_user=confirmed_by_user,
            filename=filename,
        )
        return {"status": "ok", "data": saved}
    except Exception as exc:
        return _format_error(exc)


def upsert_chapter_progress_tool(
    workspace_id: str,
    chapter_code: str,
    chapter_title: str,
    mastery_status: str = "reading",
    weak_points: Optional[str] = None,
) -> dict[str, Any]:
    """Cập nhật tiến độ học tập của một chương vào bảng study_progress.

    Args:
        workspace_id: Mã Subject Workspace.
        chapter_code: Mã chương (vd: 'CH01', 'CH02').
        chapter_title: Tên chương.
        mastery_status: Chỉ nhận 'not_started', 'reading', 'practicing', 'reviewed' hoặc 'mastered'.
        weak_points: Các điểm còn yếu hoặc hay nhầm cần ôn lại (tùy chọn).
    """
    try:
        row = subject_service.upsert_chapter_progress(
            workspace_id=workspace_id,
            chapter_code=chapter_code,
            chapter_title=chapter_title,
            mastery_status=mastery_status,
            weak_points=weak_points,
        )
        return {"status": "ok", "data": row}
    except Exception as exc:
        return _format_error(exc)


def get_study_progress_tool(workspace_id: str) -> dict[str, Any]:
    """Xem tiến độ học tập tất cả các chương của một môn học.

    Args:
        workspace_id: Mã Subject Workspace.
    """
    try:
        rows = subject_service.get_study_progress(workspace_id=workspace_id)
        return {"status": "ok", "count": len(rows), "data": rows}
    except Exception as exc:
        return _format_error(exc)


def export_study_progress_handoff_tool(
    workspace_id: str,
    milestone: str,
    status: str = "in_progress",
    completed_tasks: Optional[list[str]] = None,
    next_actions: Optional[list[str]] = None,
    progress_percent: Optional[int] = None,
) -> dict[str, Any]:
    """Xuất báo cáo tiến độ học tập chuẩn Handoff JSON vào data/handoff/inbox/ để bàn giao về Student Agent.

    Args:
        workspace_id: Mã Subject Workspace.
        milestone: Tên mốc học tập (vd: 'Hoàn thành ôn tập Chương 1').
        status: Trạng thái mốc ('pending', 'in_progress', 'completed', 'blocked').
        completed_tasks: Danh sách nội dung đã học/làm xong (tùy chọn).
        next_actions: Danh sách việc ôn tập tiếp theo để Student Agent tạo task (tùy chọn).
        progress_percent: Phần trăm tiến độ môn học 0-100 nếu người dùng cung cấp (tùy chọn).
    """
    try:
        result = subject_service.export_study_progress_handoff(
            workspace_id=workspace_id,
            milestone=milestone,
            status=status,
            completed_tasks=completed_tasks,
            next_actions=next_actions,
            progress_percent=progress_percent,
        )
        return {"status": "ok", "data": result}
    except Exception as exc:
        return _format_error(exc)