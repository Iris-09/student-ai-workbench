from src.services import (
    calendar_service,
    quick_note_service,
    task_service,
    workspace_admin_service,
    workspace_service,
)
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

    # ==============================================================================
# M5: STUDY SCHEDULING & GOOGLE CALENDAR TOOLS
# ==============================================================================


def get_calendar_connection_status_tool() -> dict[str, Any]:
    """Kiểm tra trạng thái kết nối Google Calendar OAuth2 hiện tại (đã có credentials.json / token.json hay đang chạy chế độ local SQLite)."""
    try:
        status = calendar_service.get_calendar_connection_status()
        return {"status": "ok", "data": status}
    except Exception as exc:
        return _format_error(exc)


def list_schedule_blocks_tool(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    workspace_id: Optional[str] = None,
    include_google: bool = True,
) -> dict[str, Any]:
    """Liệt kê các khối lịch học đã lên kế hoạch trong SQLite (có thể gộp thêm sự kiện từ Google Calendar nếu đã kết nối).

    Args:
        start_date: Ngày bắt đầu lọc ('YYYY-MM-DD' hoặc ISO-8601, tùy chọn).
        end_date: Ngày kết thúc lọc ('YYYY-MM-DD' hoặc ISO-8601, tùy chọn).
        workspace_id: Lọc theo 1 workspace cụ thể (tùy chọn).
        include_google: True nếu muốn gộp thêm sự kiện từ Google Calendar (chỉ hoạt động khi đã có credentials.json).
    """
    try:
        blocks = calendar_service.list_schedule_blocks(
            start_date=start_date,
            end_date=end_date,
            workspace_id=workspace_id,
            include_google=include_google,
        )
        return {"status": "ok", "count": len(blocks), "data": blocks}
    except Exception as exc:
        return _format_error(exc)


def check_schedule_conflicts_tool(
    start_time: str,
    end_time: str,
    check_google: bool = True,
) -> dict[str, Any]:
    """Kiểm tra xem khoảng thời gian dự kiến có bị trùng với lịch học nào trong hệ thống hay không.

    Args:
        start_time: Thời gian bắt đầu dạng 'YYYY-MM-DDTHH:MM' (vd: '2026-12-05T19:00').
        end_time: Thời gian kết thúc dạng 'YYYY-MM-DDTHH:MM' (vd: '2026-12-05T21:00').
        check_google: True nếu muốn đối chiếu thêm với Google Calendar.
    """
    try:
        conflicts = calendar_service.check_conflicts(
            start_time=start_time,
            end_time=end_time,
            check_google=check_google,
        )
        return {
            "status": "ok",
            "has_conflicts": len(conflicts) > 0,
            "count": len(conflicts),
            "data": conflicts,
        }
    except Exception as exc:
        return _format_error(exc)


def suggest_study_slots_tool(
    date_str: str,
    duration_hours: float = 2.0,
    work_start_hour: int = 8,
    work_end_hour: int = 22,
    check_google: bool = True,
) -> dict[str, Any]:
    """Quét lịch trong ngày để đề xuất các khung giờ trống phù hợp cho một buổi học.

    Args:
        date_str: Ngày cần tìm giờ trống theo định dạng 'YYYY-MM-DD'.
        duration_hours: Thời lượng buổi học tính bằng giờ (mặc định 2.0, tối đa 12.0).
        work_start_hour: Giờ bắt đầu học trong ngày (mặc định 8).
        work_end_hour: Giờ kết thúc học trong ngày (mặc định 22).
        check_google: True nếu muốn tránh cả các sự kiện bận trên Google Calendar.
    """
    try:
        slots = calendar_service.suggest_study_slots(
            date_str=date_str,
            duration_hours=duration_hours,
            work_start_hour=work_start_hour,
            work_end_hour=work_end_hour,
            check_google=check_google,
        )
        return {"status": "ok", "count": len(slots), "data": slots}
    except Exception as exc:
        return _format_error(exc)


def create_schedule_block_tool(
    workspace_id: str,
    title: str,
    start_time: str,
    end_time: str,
    task_id: Optional[int] = None,
    notes: Optional[str] = None,
    sync_to_google: bool = False,
    confirmed_by_user: bool = False,
) -> dict[str, Any]:
    """Tạo một khối lịch học trong SQLite và (tùy chọn) đồng bộ lên Google Calendar.

    BẮT BUỘC đặt confirmed_by_user=False ở lần gọi đầu tiên hoặc hỏi xác nhận người dùng trước.
    Chỉ đặt confirmed_by_user=True SAU KHI người dùng xác nhận rõ ràng khung giờ và đích lưu.

    Args:
        workspace_id: Mã workspace hợp lệ trong Project Registry.
        title: Tiêu đề buổi học / khối làm việc.
        start_time: Giờ bắt đầu dạng 'YYYY-MM-DDTHH:MM'.
        end_time: Giờ kết thúc dạng 'YYYY-MM-DDTHH:MM'.
        task_id: ID task liên quan thuộc cùng workspace_id (tùy chọn).
        notes: Ghi chú chi tiết cho buổi học (tùy chọn).
        sync_to_google: True nếu người dùng muốn đẩy sự kiện lên Google Calendar.
        confirmed_by_user: Chỉ đặt True SAU KHI người dùng đã xác nhận đồng ý tạo lịch.
    """
    try:
        created = calendar_service.create_schedule_block(
            workspace_id=workspace_id,
            title=title,
            start_time=start_time,
            end_time=end_time,
            task_id=task_id,
            notes=notes,
            sync_to_google=sync_to_google,
            confirmed_by_user=confirmed_by_user,
        )
        return {"status": "ok", "data": created}
    except Exception as exc:
        return _format_error(exc)


def delete_schedule_block_tool(
    block_id: int,
    confirmed_by_user: bool = False,
) -> dict[str, Any]:
    """Hủy một khối lịch học theo block_id (và xóa sự kiện trên Google Calendar nếu đã đồng bộ).

    BẮT BUỘC hỏi xác nhận trước; chỉ đặt confirmed_by_user=True SAU KHI người dùng đồng ý hủy.

    Args:
        block_id: ID số nguyên của khối lịch học cần hủy.
        confirmed_by_user: Chỉ đặt True SAU KHI người dùng xác nhận đồng ý hủy.
    """
    try:
        deleted = calendar_service.delete_schedule_block(
            block_id=block_id,
            confirmed_by_user=confirmed_by_user,
        )
        return {"status": "ok", "data": deleted}
    except Exception as exc:
        return _format_error(exc)

    # ==============================================================================
# M6.5: WORKSPACE CRUD TOOLS (DONG BO 2 CHIEU VOI DASHBOARD)
# ==============================================================================


def create_workspace_tool(
    name: str,
    workspace_type: str = "subject",
    course_code: str = "",
    semester: str = "",
    description: str = "",
    custom_id: str = "",
) -> dict[str, Any]:
    """Tạo một workspace mới (đồ án hoặc môn học) trong Project Registry và tự tạo thư mục nếu là môn học.

    Args:
        name: Tên hiển thị của đồ án hoặc môn học (vd: 'Thiết bị và Mạch điện tử').
        workspace_type: Loại workspace, chỉ nhận 'subject' (môn học) hoặc 'project' (đồ án).
        course_code: Mã môn học nếu là môn học (vd: 'CE124', tùy chọn).
        semester: Học kỳ (vd: 'HK1 2026-2027', tùy chọn).
        description: Mô tả ngắn về workspace (tùy chọn).
        custom_id: Mã workspace_id tùy chọn (để trống hệ thống sẽ tự sinh từ tên).
    """
    try:
        created = workspace_admin_service.create_workspace(
            name=name,
            ws_type=workspace_type,
            course_code=course_code,
            semester=semester,
            description=description,
            custom_id=custom_id,
        )
        return {"status": "ok", "data": created}
    except Exception as exc:
        return _format_error(exc)


def update_workspace_info_tool(
    workspace_id: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    course_code: Optional[str] = None,
    semester: Optional[str] = None,
) -> dict[str, Any]:
    """Cập nhật tên, mô tả, mã môn hoặc học kỳ của một workspace hiện có.

    Args:
        workspace_id: Mã workspace cần cập nhật.
        name: Tên mới (tùy chọn).
        description: Mô tả mới (tùy chọn).
        course_code: Mã môn mới nếu là môn học (tùy chọn).
        semester: Học kỳ mới nếu là môn học (tùy chọn).
    """
    try:
        updated = workspace_admin_service.update_workspace_info(
            workspace_id=workspace_id,
            name=name,
            description=description,
            course_code=course_code,
            semester=semester,
        )
        return {"status": "ok", "data": updated}
    except Exception as exc:
        return _format_error(exc)


def delete_workspace_tool(
    workspace_id: str,
    confirmed_by_user: bool = False,
) -> dict[str, Any]:
    """Xóa một workspace khỏi Project Registry SQLite (chỉ gọi với confirmed_by_user=True SAU KHI người dùng xác nhận).

    Args:
        workspace_id: Mã workspace cần xóa.
        confirmed_by_user: Phải để False ở lần gọi đầu; chỉ đặt True sau khi người dùng xác nhận đồng ý xóa.
    """
    if not confirmed_by_user:
        return {
            "status": "confirmation_required",
            "message": (
                f"Cần người dùng xác nhận trước khi xóa workspace '{workspace_id}' "
                "(sẽ xóa các task và lịch liên quan trong SQLite, giữ nguyên file trên ổ cứng)."
            ),
        }
    try:
        deleted = workspace_admin_service.delete_workspace(workspace_id)
        return {"status": "ok", "data": deleted}
    except Exception as exc:
        return _format_error(exc)

    # ==============================================================================
# M7: QUICK CAPTURE TOOLS (PHAN LOAI GHI CHU NHANH THANH TASK)
# ==============================================================================


def list_quick_notes_tool(status: str = "inbox") -> dict[str, Any]:
    """Liệt kê các ghi chú nhanh (Quick Capture) đang chờ phân loại.

    Args:
        status: Trạng thái lọc ('inbox' để lấy ghi chú chưa xử lý, hoặc 'processed').
    """
    try:
        notes = quick_note_service.list_quick_notes(status=status)
        return {"status": "ok", "data": notes}
    except Exception as exc:
        return _format_error(exc)


def mark_quick_note_processed_tool(note_id: int) -> dict[str, Any]:
    """Đánh dấu một ghi chú nhanh đã được xử lý/phân loại xong.

    Args:
        note_id: ID của ghi chú nhanh trong bảng quick_notes.
    """
    try:
        quick_note_service.mark_note_processed(note_id)
        return {"status": "ok", "note_id": note_id, "new_status": "processed"}
    except Exception as exc:
        return _format_error(exc)