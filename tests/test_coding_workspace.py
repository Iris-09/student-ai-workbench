import json
import shutil
import subprocess
import sys
from pathlib import Path

from src.handoff import handoff_service as hs
from src.registry.coding_template import init_coding_workspace

TMP_ROOT = Path("data/_tmp_coding_test")
TMP_DB = TMP_ROOT / "test_workbench.db"
TMP_PROJECT = TMP_ROOT / "smart-photobooth"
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
        # 1. Khoi tao Coding Workspace tu template
        res = init_coding_workspace(
            workspace_id="proj_smart_photobooth",
            project_name="Đồ án 1 - Smart Photobooth",
            description="Test prototype Smart Photobooth",
            target_dir=TMP_PROJECT,
            inbox_dir=TMP_INBOX,
            db_path=TMP_DB,
        )
        assert len(res["created_files"]) == 3
        assert (TMP_PROJECT / "AGENT_RULES.md").exists()
        assert (TMP_PROJECT / "PROJECT_CONTEXT.md").exists()
        export_script = TMP_PROJECT / "handoff" / "export_handoff.py"
        assert export_script.exists()

        # 2. Kiem tra idempotent: khong ghi de chinh sua cua nguoi dung trong PROJECT_CONTEXT.md
        ctx_file = TMP_PROJECT / "PROJECT_CONTEXT.md"
        ctx_file.write_text("# Custom user edits\n", encoding="utf-8")
        res2 = init_coding_workspace(
            workspace_id="proj_smart_photobooth",
            project_name="Đồ án 1 - Smart Photobooth",
            description="Test prototype Smart Photobooth",
            target_dir=TMP_PROJECT,
            inbox_dir=TMP_INBOX,
            db_path=TMP_DB,
        )
        assert res2["created_files"] == []
        assert ctx_file.read_text(encoding="utf-8") == "# Custom user edits\n"

        # 3. Chay export_handoff.py voi bao cao hop le va nhap vao SQLite
        latest_json = TMP_PROJECT / "handoff" / "latest_update.json"
        valid_report = {
            "schema_version": "1.0",
            "report_id": "rep_proj_smart_photobooth_m4_01",
            "workspace_id": "proj_smart_photobooth",
            "project_name": "Đồ án 1 - Smart Photobooth",
            "source_agent": "antigravity_coding_agent",
            "milestone": "Edge Deployment Prep",
            "status": "in_progress",
            "progress_percent": 60,
            "completed_tasks": ["Hoan thien Face Mesh AR filter"],
            "next_actions": [
                {
                    "title": "Dong goi Docker cho Raspberry Pi",
                    "priority": "high",
                    "estimated_hours": 4.0,
                    "suggested_deadline": "2026-12-10",
                }
            ],
            "blockers": [],
            "relevant_decisions": ["Giam do phan giai webcam xuong 640x480"],
        }
        latest_json.write_text(json.dumps(valid_report, ensure_ascii=False, indent=2), encoding="utf-8")

        proc_ok = subprocess.run(
            [sys.executable, str(export_script)],
            capture_output=True,
            text=True,
        )
        assert proc_ok.returncode == 0, f"Export hop le bi loi: {proc_ok.stderr}"
        inbox_files = hs.list_inbox_files(inbox_dir=TMP_INBOX)
        assert "rep_proj_smart_photobooth_m4_01.json" in inbox_files

        imported = hs.import_project_update_file(
            "rep_proj_smart_photobooth_m4_01.json",
            db_path=TMP_DB,
            inbox_dir=TMP_INBOX,
            processed_dir=TMP_PROCESSED,
            rejected_dir=TMP_REJECTED,
        )
        assert imported["workspace_id"] == "proj_smart_photobooth"
        assert imported["progress_percent"] == 60
        assert len(imported["created_tasks"]) == 1

        # 4. Kiem tra chan bao cao ghi nham workspace_id cua du an khac
        wrong_report = dict(valid_report)
        wrong_report["report_id"] = "rep_wrong_ws_02"
        wrong_report["workspace_id"] = "proj_embedded_design"
        latest_json.write_text(json.dumps(wrong_report, ensure_ascii=False, indent=2), encoding="utf-8")

        proc_bad = subprocess.run(
            [sys.executable, str(export_script)],
            capture_output=True,
            text=True,
        )
        assert proc_bad.returncode != 0, "Phai tu choi export khi workspace_id khong khop!"
        assert "rep_wrong_ws_02.json" not in hs.list_inbox_files(inbox_dir=TMP_INBOX)

        print("TAT CA 4 KIEM THU CODING WORKSPACE (M4) DEU DAT (PASS)!")
    finally:
        if TMP_ROOT.exists():
            shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    run_checks()