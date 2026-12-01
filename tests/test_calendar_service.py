import shutil
from pathlib import Path

from src.db.seed import seed_initial_workspaces
from src.services import calendar_service as cs, task_service as ts
from src.services.workspace_service import ConfirmationRequiredError, ValidationError

TMP_ROOT = Path("data/_tmp_calendar_test")
TMP_DB = TMP_ROOT / "test_workbench.db"


def run_checks() -> None:
    if TMP_ROOT.exists():
        shutil.rmtree(TMP_ROOT)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)

    try:
        seed_initial_workspaces(TMP_DB)

        pb_task = ts.create_task(
            "proj_smart_photobooth",
            "Toi uu FPS tren Raspberry Pi",
            priority="high",
            deadline="2026-12-10",
            db_path=TMP_DB,
        )
        emb_task = ts.create_task(
            "proj_embedded_design",
            "Ve so do mach STM32",
            priority="high",
            db_path=TMP_DB,
        )

        # 1. Chan tao lich khi chua co xac nhan (Human-in-the-loop)
        try:
            cs.create_schedule_block(
                workspace_id="proj_smart_photobooth",
                title="Code toi uu FPS",
                start_time="2026-12-05T09:00",
                end_time="2026-12-05T11:00",
                task_id=pb_task["id"],
                confirmed_by_user=False,
                db_path=TMP_DB,
            )
            raise AssertionError("Phai chan tao lich khi confirmed_by_user=False!")
        except ConfirmationRequiredError:
            pass

        # 2. Chan gan task_id cua workspace khac (Context Isolation)
        try:
            cs.create_schedule_block(
                workspace_id="proj_smart_photobooth",
                title="Lich sai task",
                start_time="2026-12-05T09:00",
                end_time="2026-12-05T11:00",
                task_id=emb_task["id"],
                confirmed_by_user=True,
                db_path=TMP_DB,
            )
            raise AssertionError("Phai chan gan task cua workspace khac!")
        except ValidationError:
            pass

        # 3. Tao lich hop le khi co xac nhan
        created = cs.create_schedule_block(
            workspace_id="proj_smart_photobooth",
            title="Code toi uu FPS",
            start_time="2026-12-05T09:00",
            end_time="2026-12-05T11:00",
            task_id=pb_task["id"],
            sync_to_google=False,
            confirmed_by_user=True,
            db_path=TMP_DB,
        )
        assert created["sync_status"] == "local_only"

        # 4. Chan lich trung gio
        try:
            cs.create_schedule_block(
                workspace_id="proj_embedded_design",
                title="Hoc STM32",
                start_time="2026-12-05T10:00",
                end_time="2026-12-05T12:00",
                confirmed_by_user=True,
                db_path=TMP_DB,
            )
            raise AssertionError("Phai chan lich trung khung gio!")
        except ValidationError:
            pass

        # 5. Goi y khoang gio trong nguyen khoi: khong duoc chong len 09:00-11:00
        slots = cs.suggest_study_slots(
            "2026-12-05", duration_hours=2.0, work_start_hour=8, work_end_hour=15, db_path=TMP_DB
        )
        assert len(slots) == 1
        assert slots[0]["window_start"].startswith("2026-12-05T11:00:00")
        assert slots[0]["window_end"].startswith("2026-12-05T15:00:00")
        assert slots[0]["available_hours"] == 4.0

        # 6. Huy lich bat buoc xac nhan
        try:
            cs.delete_schedule_block(created["id"], confirmed_by_user=False, db_path=TMP_DB)
            raise AssertionError("Phai chan huy lich khi chua xac nhan!")
        except ConfirmationRequiredError:
            pass

        deleted = cs.delete_schedule_block(created["id"], confirmed_by_user=True, db_path=TMP_DB)
        assert deleted["deleted_block_id"] == created["id"]
        assert len(cs.list_schedule_blocks(start_date="2026-12-05", end_date="2026-12-05", db_path=TMP_DB)) == 0

        print("TAT CA 6 KIEM THU CALENDAR SERVICE (M5) DEU DAT (PASS)!")
    finally:
        if TMP_ROOT.exists():
            shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    run_checks()