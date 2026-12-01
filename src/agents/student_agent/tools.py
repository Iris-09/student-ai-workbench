from datetime import datetime
from typing import Any, Optional

from src.config import APP_TZ, now_iso
from src.db.connection import DatabaseError
from src.handoff import handoff_service
from src.services import task_service, workspace_service
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ServiceError,
    ValidationError,
    WorkspaceNotFoundError,
)

_VIETNAMESE_WEEKDAYS = [
    "Thứ Hai",
    "Thứ Ba",
    "Thứ Tư",
    "Thứ Năm",
    "Thứ Sáu",
    "Thứ Bảy",
    "Chủ Nhật",
]


def _format_error(exc: Exception) -> dict[str, Any]:
    """Chuyen loi backend thanh phan hoi JSON co cau truc de Agent xu ly an toan."""
    if isinstance(exc, ConfirmationRequiredError):
        return {
            "status": "confirmation_required",
            "message": str(exc),
        }
    if isinstance(exc, (WorkspaceNotFoundError, ValidationError)):
        return {
            "status": "validation_error",
            "message": str(exc),
        }
    if isinstance(exc, (DatabaseError, ServiceError)):
        return {
            "status": "error",
            "message": str(exc),
        }
    return {
        "status": "error",
        "message": f"Lỗi hệ thống không mong đợi: {exc}",
    }


def get_current_datetime_tool() -> dict[str, Any]:
    """Lấy ngày giờ hiện tại theo múi giờ Asia/Ho_Chi_Minh.

    Luôn gọi tool này khi người dùng nhắc đến mốc thời gian tương đối
    như 'hôm nay', 'ngày mai', 'tuần này', 'thứ 6 tới'.
    """
    now_dt = datetime.now(APP_TZ)
    return {
        "status": "ok",
        "data": {
            "iso_datetime": now_iso(),
            "date": now_dt.strftime("%Y-%m-%d"),
            "time": now_dt.strftime("%H:%M:%S"),
            "weekday_vi": _VIETNAMESE_WEEKDAYS[now_dt.weekday()],
            "timezone": "Asia/Ho_Chi_Minh (+07:00)",
        },
    }


def list_workspaces_tool() -> dict[str, Any]:
    """Liệt kê tất cả các workspace hiện có trong Project Registry."""
    try:
        workspaces = workspace_service.list_workspaces()
        return {"status": "ok", "count": len(workspaces), "data": workspaces}
    except Exception as exc:
        return _format_error(exc)


def get_workspaces_overview_tool() -> dict[str, Any]:
    """Lấy báo cáo tổng quan công việc của cả 3 workspace (số task, quá hạn, deadline gần nhất)."""
    try:
        overview = workspace_service.get_all_workspaces_overview()
        return {"status": "ok", "count": len(overview), "data": overview}
    except Exception as exc:
        return _format_error(exc)


def update_workspace_progress_tool(
    workspace_id: str,
    progress_percent: Optional[int] = None,
    confirmed_by_user: bool = False,
) -> dict[str, Any]:
    """Cập nhật thủ công phần trăm tiến độ (0-100 hoặc None để bỏ trống) cho một workspace.

    KHÔNG tự suy đoán progress_percent. Chỉ đặt confirmed_by_user=True khi người dùng
    trực tiếp yêu cầu cập nhật con số cụ thể hoặc yêu cầu xóa trống tiến độ.

    Args:
        workspace_id: Mã workspace hợp lệ trong Project Registry.
        progress_percent: Số nguyên từ 0 đến 100, hoặc None để để trống.
        confirmed_by_user: True nếu người dùng đã trực tiếp xác nhận giá trị này.
    """
    try:
        updated = workspace_service.update_workspace_progress(
            workspace_id=workspace_id,
            progress_percent=progress_percent,
            confirmed_by_user=confirmed_by_user,
        )
        return {"status": "ok", "data": updated}
    except Exception as exc:
        return _format_error(exc)


def create_task_tool(
    workspace_id: str,
    title: str,
    priority: str = "medium",
    deadline: Optional[str] = None,
    description: Optional[str] = None,
    estimated_hours: Optional[float] = None,
) -> dict[str, Any]:
    """Tạo một công việc (task) mới vào đúng workspace được chỉ định.

    Args:
        workspace_id: Mã workspace hợp lệ (vd: 'proj_smart_photobooth', 'proj_embedded_design', 'course_main_subject').
        title: Tiêu đề ngắn gọn, rõ ràng của công việc.
        priority: Mức ưu tiên, chỉ nhận 'low', 'medium', 'high' hoặc 'urgent'. Mặc định 'medium'.
        deadline: Hạn chót theo chuẩn 'YYYY-MM-DD' hoặc ISO-8601 (tùy chọn).
        description: Mô tả chi tiết công việc (tùy chọn).
        estimated_hours: Số giờ dự kiến lớn hơn 0 (tùy chọn).
    """
    try:
        created = task_service.create_task(
            workspace_id=workspace_id,
            title=title,
            description=description,
            priority=priority,
            deadline=deadline,
            estimated_hours=estimated_hours,
        )
        return {"status": "ok", "data": created}
    except Exception as exc:
        return _format_error(exc)


def list_tasks_tool(
    workspace_id: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
) -> dict[str, Any]:
    """Xem danh sách công việc, hỗ trợ lọc theo workspace, trạng thái và mức ưu tiên.

    Args:
        workspace_id: Mã workspace cần lọc. Bỏ trống (None) nếu muốn xem tất cả workspace.
        status: Lọc theo trạng thái ('todo', 'in_progress', 'done', 'blocked').
        priority: Lọc theo mức ưu tiên ('low', 'medium', 'high', 'urgent').
    """
    try:
        tasks = task_service.list_tasks(
            workspace_id=workspace_id,
            status=status,
            priority=priority,
        )
        return {"status": "ok", "count": len(tasks), "data": tasks}
    except Exception as exc:
        return _format_error(exc)


def update_task_tool(
    workspace_id: str,
    task_id: int,
    title: Optional[str] = None,
    description: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    deadline: Optional[str] = None,
    estimated_hours: Optional[float] = None,
    confirm_deadline_overwrite: bool = False,
) -> dict[str, Any]:
    """Cập nhật thông tin một công việc thuộc đúng workspace_id.

    Backend sẽ chặn nếu task_id không thuộc workspace_id hoặc nếu ghi đè deadline chính thức
    khi confirm_deadline_overwrite=False.

    Args:
        workspace_id: Mã workspace sở hữu task này.
        task_id: ID số nguyên của task cần sửa.
        title: Tiêu đề mới (tùy chọn).
        description: Mô tả mới (tùy chọn).
        priority: Mức ưu tiên mới ('low', 'medium', 'high', 'urgent').
        status: Trạng thái mới ('todo', 'in_progress', 'done', 'blocked').
        deadline: Deadline mới theo chuẩn 'YYYY-MM-DD' hoặc ISO-8601 (tùy chọn).
        estimated_hours: Thời lượng dự kiến mới lớn hơn 0 (tùy chọn).
        confirm_deadline_overwrite: Chỉ đặt True SAU KHI người dùng xác nhận đồng ý ghi đè deadline cũ.
    """
    try:
        updated = task_service.update_task(
            workspace_id=workspace_id,
            task_id=task_id,
            title=title,
            description=description,
            priority=priority,
            status=status,
            deadline=deadline,
            estimated_hours=estimated_hours,
            confirm_deadline_overwrite=confirm_deadline_overwrite,
        )
        return {"status": "ok", "data": updated}
    except Exception as exc:
        return _format_error(exc)


def complete_task_tool(workspace_id: str, task_id: int) -> dict[str, Any]:
    """Đánh dấu một công việc là đã hoàn thành ('done') trong đúng workspace_id.

    Args:
        workspace_id: Mã workspace sở hữu task.
        task_id: ID số nguyên của task cần hoàn thành.
    """
    try:
        updated = task_service.complete_task(workspace_id=workspace_id, task_id=task_id)
        return {"status": "ok", "data": updated}
    except Exception as exc:
        return _format_error(exc)


def delete_task_tool(
    workspace_id: str,
    task_id: int,
    confirm_important_delete: bool = False,
) -> dict[str, Any]:
    """Xóa một công việc trong đúng workspace_id.

    Task có mức ưu tiên 'high' hoặc 'urgent' sẽ bị chặn nếu confirm_important_delete=False.

    Args:
        workspace_id: Mã workspace sở hữu task.
        task_id: ID số nguyên của task cần xóa.
        confirm_important_delete: Chỉ đặt True SAU KHI người dùng xác nhận đồng ý xóa task quan trọng.
    """
    try:
        result = task_service.delete_task(
            workspace_id=workspace_id,
            task_id=task_id,
            confirm_important_delete=confirm_important_delete,
        )
        return {"status": "ok", "data": result}
    except Exception as exc:
        return _format_error(exc)


def get_upcoming_tasks_tool(
    days: int = 7,
    workspace_id: Optional[str] = None,
) -> dict[str, Any]:
    """Xem các công việc chưa hoàn thành có deadline trong vòng `days` ngày tới.

    Args:
        days: Số ngày tới cần kiểm tra (mặc định 7, phải >= 1).
        workspace_id: Lọc theo 1 workspace cụ thể (bỏ trống để xem cả 3 workspace).
    """
    try:
        tasks = task_service.get_upcoming_tasks(days=days, workspace_id=workspace_id)
        return {"status": "ok", "days": days, "count": len(tasks), "data": tasks}
    except Exception as exc:
        return _format_error(exc)


def get_overdue_tasks_tool(workspace_id: Optional[str] = None) -> dict[str, Any]:
    """Xem các công việc chưa hoàn thành nhưng đã quá deadline so với hiện tại.

    Args:
        workspace_id: Lọc theo 1 workspace cụ thể (bỏ trống để xem cả 3 workspace).
    """
    try:
        tasks = task_service.get_overdue_tasks(workspace_id=workspace_id)
        return {"status": "ok", "count": len(tasks), "data": tasks}
    except Exception as exc:
        return _format_error(exc)


# ==============================================================================
# M2: PROJECT HANDOFF & WEEKLY REPORT TOOLS
# ==============================================================================


def list_handoff_inbox_tool() -> dict[str, Any]:
    """Liệt kê các file báo cáo tiến độ (.json) đang chờ nhập trong thư mục data/handoff/inbox."""
    try:
        files = handoff_service.list_inbox_files()
        return {"status": "ok", "count": len(files), "files": files}
    except Exception as exc:
        return _format_error(exc)


def import_project_update_file_tool(filename: str) -> dict[str, Any]:
    """Nhập một file báo cáo tiến độ (.json) từ thư mục data/handoff/inbox vào SQLite.

    File hợp lệ sẽ cập nhật đúng workspace_id và chuyển sang processed/.
    File sai định dạng, sai workspace_id hoặc trùng report_id sẽ bị từ chối và chuyển sang rejected/.

    Args:
        filename: Tên file .json nằm trong thư mục inbox (vd: 'photobooth_update.json').
    """
    try:
        result = handoff_service.import_project_update_file(filename=filename)
        return {"status": "ok", "data": result}
    except Exception as exc:
        return _format_error(exc)


def import_project_update_json_tool(json_content: str) -> dict[str, Any]:
    """Nhập trực tiếp một báo cáo tiến độ dạng chuỗi JSON do người dùng dán vào khung chat.

    Args:
        json_content: Chuỗi JSON hợp lệ theo chuẩn ProjectUpdateReport schema.
    """
    try:
        result = handoff_service.import_project_update_data(raw_data=json_content)
        return {"status": "ok", "data": result}
    except Exception as exc:
        return _format_error(exc)


def get_project_status_tool(workspace_id: str) -> dict[str, Any]:
    """Xem trạng thái chi tiết của một workspace: tiến độ, milestones, task đang mở và lịch sử Handoff gần nhất.

    Args:
        workspace_id: Mã workspace hợp lệ trong Project Registry.
    """
    try:
        status = handoff_service.get_project_status(workspace_id=workspace_id)
        return {"status": "ok", "data": status}
    except Exception as exc:
        return _format_error(exc)


def export_project_update_template_tool(
    workspace_id: str,
    milestone: str = "Milestone hiện tại",
) -> dict[str, Any]:
    """Xuất khung báo cáo JSON chuẩn (template) cho một workspace để Coding Agent hoặc Subject Agent điền thông tin.

    Args:
        workspace_id: Mã workspace hợp lệ trong Project Registry.
        milestone: Tên milestone dự kiến báo cáo.
    """
    try:
        template = handoff_service.export_project_update_template(
            workspace_id=workspace_id,
            milestone=milestone,
        )
        return {"status": "ok", "data": template}
    except Exception as exc:
        return _format_error(exc)


def generate_weekly_report_tool(days: int = 7) -> dict[str, Any]:
    """Tạo báo cáo tổng hợp tuần cho cả 3 workspace: tiến độ, task vừa xong, deadline sắp tới, quá hạn và các bản Handoff gần nhất.

    Args:
        days: Số ngày gần nhất cần tổng hợp (mặc định 7).
    """
    try:
        report = handoff_service.generate_weekly_report(days=days)
        return {"status": "ok", "data": report}
    except Exception as exc:
        return _format_error(exc)