from pathlib import Path
from src.db.seed import seed_initial_workspaces
from src.services import task_service as ts
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ValidationError,
    WorkspaceNotFoundError,
    get_all_workspaces_overview,
)

TMP_DB = Path("data/db/_tmp_verify.db")


def run_checks() -> None:
    TMP_DB.unlink(missing_ok=True)
    try:
        seed_initial_workspaces(TMP_DB)

        # 1. Tao task hop le cho Smart Photobooth
        t1 = ts.create_task(
            "proj_smart_photobooth",
            "Hoan thanh AR Overlay",
            priority="high",
            deadline="2026-12-05",
            db_path=TMP_DB,
        )
        assert t1["workspace_id"] == "proj_smart_photobooth"

        # 2. Kiem tra co lap: Embedded Design khong thay task cua Photobooth
        assert len(ts.list_tasks("proj_embedded_design", db_path=TMP_DB)) == 0

        # 3. Chan cap nhat nham workspace
        try:
            ts.update_task("proj_embedded_design", t1["id"], title="Sua nham", db_path=TMP_DB)
            raise AssertionError("Phai chan cap nhat nham workspace!")
        except ValidationError:
            pass

        # 4. Chan ghi de deadline khi chua xac nhan
        try:
            ts.update_task("proj_smart_photobooth", t1["id"], deadline="2026-12-20", db_path=TMP_DB)
            raise AssertionError("Phai chan ghi de deadline khi chua xac nhan!")
        except ConfirmationRequiredError:
            pass

        # 5. Chan xoa task quan trong (high) khi chua xac nhan
        try:
            ts.delete_task("proj_smart_photobooth", t1["id"], db_path=TMP_DB)
            raise AssertionError("Phai chan xoa task quan trong khi chua xac nhan!")
        except ConfirmationRequiredError:
            pass

        # 6. Chan workspace_id, priority, deadline khong hop le
        for bad_call in (
            lambda: ts.create_task("proj_khong_ton_tai", "A", db_path=TMP_DB),
            lambda: ts.create_task("course_main_subject", "B", priority="sieu_gap", db_path=TMP_DB),
            lambda: ts.create_task("course_main_subject", "C", deadline="2026-02-30", db_path=TMP_DB),
        ):
            try:
                bad_call()
                raise AssertionError("Phai bao loi du lieu khong hop le!")
            except (ValidationError, WorkspaceNotFoundError):
                pass

        # 7. Tong quan 3 workspace
        overview = get_all_workspaces_overview(db_path=TMP_DB)
        assert len(overview) == 3

        print("TAT CA 7 KIEM THU BACKEND DEU DAT (PASS)!")
    finally:
        TMP_DB.unlink(missing_ok=True)
        Path("data/db/_tmp_verify.db-wal").unlink(missing_ok=True)
        Path("data/db/_tmp_verify.db-shm").unlink(missing_ok=True)


if __name__ == "__main__":
    run_checks()