import json
import shutil
from pathlib import Path

from src.db.seed import seed_initial_workspaces
from src.handoff import handoff_service as hs
from src.services import task_service as ts, workspace_service as ws
from src.services.workspace_service import ValidationError

TMP_ROOT = Path("data/_tmp_handoff_test")
TMP_DB = TMP_ROOT / "test_workbench.db"
TMP_INBOX = TMP_ROOT / "inbox"
TMP_PROCESSED = TMP_ROOT / "processed"
TMP_REJECTED = TMP_ROOT / "rejected"


def run_checks() -> None:
    if TMP_ROOT.exists():
        shutil.rmtree(TMP_ROOT)
    TMP_INBOX.mkdir(parents=True, exist_ok=True)
    TMP_PROCESSED.mkdir(parents=True, exist_ok=True)
    TMP_REJECTED.mkdir(parents=True, exist_ok=True)

    try:
        seed_initial_workspaces(TMP_DB)

        # Tao san 1 task ben Embedded Design de kiem chung khong bi anh huong
        ts.create_task(
            "proj_embedded_design",
            "Chon vi dieu khien STM32",
            priority="high",
            deadline="2026-12-08",
            db_path=TMP_DB,
        )
        # Tao san 1 task ben Smart Photobooth de kiem tra tu dong danh dau 'done'
        existing_pb = ts.create_task(
            "proj_smart_photobooth",
            "Integrated Face Mesh",
            priority="high",
            db_path=TMP_DB,
        )

        # 1. Ghi 1 file JSON hop le cua Smart Photobooth vao inbox
        valid_payload = {
            "schema_version": "1.0",
            "report_id": "rep_photobooth_001",
            "workspace_id": "proj_smart_photobooth",
            "project_name": "Đồ án 1 - Smart Photobooth",
            "source_agent": "antigravity_coding_agent",
            "milestone": "Face Mesh Integration",
            "status": "completed",
            "progress_percent": 45,
            "completed_tasks": ["Integrated Face Mesh"],
            "next_actions": [
                {
                    "title": "Implement AR Overlay",
                    "priority": "high",
                    "estimated_hours": 5.0,
                    "suggested_deadline": "2026-12-06",
                }
            ],
            "blockers": [],
            "relevant_decisions": ["Chot do phan giai 640x480 cho RPi"],
        }
        (TMP_INBOX / "photobooth_update.json").write_text(
            json.dumps(valid_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # 2. Nhap file hop le tu inbox
        res = hs.import_project_update_file(
            "photobooth_update.json",
            db_path=TMP_DB,
            inbox_dir=TMP_INBOX,
            processed_dir=TMP_PROCESSED,
            rejected_dir=TMP_REJECTED,
        )
        assert res["workspace_id"] == "proj_smart_photobooth"
        assert res["progress_percent"] == 45
        assert existing_pb["id"] in res["matched_completed_task_ids"]
        assert len(res["created_tasks"]) == 1
        assert (TMP_PROCESSED / "photobooth_update.json").exists()
        assert not (TMP_INBOX / "photobooth_update.json").exists()

        # 3. Kiem tra Context Isolation: Embedded Design & Course khong thay doi progress
        emb = ws.get_workspace("proj_embedded_design", db_path=TMP_DB)
        course = ws.get_workspace("course_main_subject", db_path=TMP_DB)
        pb = ws.get_workspace("proj_smart_photobooth", db_path=TMP_DB)
        assert pb["progress_percent"] == 45
        assert emb["progress_percent"] is None
        assert course["progress_percent"] is None
        assert len(ts.list_tasks("proj_embedded_design", db_path=TMP_DB)) == 1

        # 4. Kiem tra chong nhap trung report_id
        (TMP_INBOX / "dup_update.json").write_text(
            json.dumps(valid_payload, ensure_ascii=False), encoding="utf-8"
        )
        try:
            hs.import_project_update_file(
                "dup_update.json",
                db_path=TMP_DB,
                inbox_dir=TMP_INBOX,
                processed_dir=TMP_PROCESSED,
                rejected_dir=TMP_REJECTED,
            )
            raise AssertionError("Phai tu choi bao cao trung report_id!")
        except ValidationError:
            assert (TMP_REJECTED / "dup_update.json").exists()

        # 5. Kiem tra tu choi file JSON loi (sai progress > 100) va chuyen sang rejected/
        bad_payload = {
            "report_id": "rep_bad_002",
            "workspace_id": "proj_smart_photobooth",
            "milestone": "Bad Test",
            "progress_percent": 180,
        }
        (TMP_INBOX / "bad_update.json").write_text(json.dumps(bad_payload), encoding="utf-8")
        try:
            hs.import_project_update_file(
                "bad_update.json",
                db_path=TMP_DB,
                inbox_dir=TMP_INBOX,
                processed_dir=TMP_PROCESSED,
                rejected_dir=TMP_REJECTED,
            )
            raise AssertionError("Phai tu choi JSON sai schema!")
        except ValidationError:
            assert (TMP_REJECTED / "bad_update.json").exists()

        # 6. Kiem tra chan path traversal (doc file ngoai inbox)
        try:
            hs.import_project_update_file(
                "..\\test_workbench.db",
                db_path=TMP_DB,
                inbox_dir=TMP_INBOX,
                processed_dir=TMP_PROCESSED,
                rejected_dir=TMP_REJECTED,
            )
            raise AssertionError("Phai chan doc file ngoai thu muc inbox!")
        except ValidationError:
            pass

        # 7. Kiem tra get_project_status, export_template va generate_weekly_report
        status = hs.get_project_status("proj_smart_photobooth", db_path=TMP_DB)
        assert status["task_summary"]["done"] == 1
        assert status["task_summary"]["todo"] == 1
        assert len(status["recent_handoff_reports"]) == 1

        tpl = hs.export_project_update_template("proj_embedded_design", db_path=TMP_DB)
        assert tpl["workspace_id"] == "proj_embedded_design"

        weekly = hs.generate_weekly_report(days=7, db_path=TMP_DB)
        assert len(weekly["workspaces_overview"]) == 3
        assert len(weekly["recent_handoff_updates"]) == 1

        print("TAT CA 7 KIEM THU HANDOFF (M2) DEU DAT (PASS)!")
    finally:
        if TMP_ROOT.exists():
            shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    run_checks()