from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

EXPECTED_WORKSPACE_ID = "{{WORKSPACE_ID}}"
WORKBENCH_INBOX_DIR = Path(r"{{WORKBENCH_INBOX_DIR}}")
DEFAULT_SOURCE = Path(__file__).resolve().parent / "latest_update.json"


def export_report(source_path: Path) -> Path:
    if not source_path.exists() or not source_path.is_file():
        raise FileNotFoundError(
            f"Khong tim thay file bao cao tai: {source_path}\n"
            "Hay yeu cau Coding Agent tao file 'handoff/latest_update.json' truoc."
        )

    try:
        payload = json.loads(source_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"File JSON sai cu phap: {exc}") from exc

    # Kiem tra nhanh khoa co lap workspace_id truoc khi gui sang Workbench
    ws_id = str(payload.get("workspace_id", "")).strip()
    if ws_id != EXPECTED_WORKSPACE_ID:
        raise ValueError(
            f"TU CHOI GUI: workspace_id trong bao cao la '{ws_id}', "
            f"khong khop voi du an nay ('{EXPECTED_WORKSPACE_ID}')."
        )

    report_id = str(payload.get("report_id", "")).strip()
    if not report_id:
        raise ValueError("Thieu truong bat buoc 'report_id' trong JSON.")

    WORKBENCH_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{report_id}.json"
    dest_path = WORKBENCH_INBOX_DIR / safe_name

    if dest_path.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = WORKBENCH_INBOX_DIR / f"{report_id}_{stamp}.json"

    shutil.copy2(source_path, dest_path)
    return dest_path


if __name__ == "__main__":
    src = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_SOURCE
    try:
        exported = export_report(src)
        print("Da gui bao cao Handoff thanh cong sang Student Agent Inbox:")
        print(f"  Workspace : {EXPECTED_WORKSPACE_ID}")
        print(f"  File dich : {exported}")
        print("Buoc tiep theo: Mo Student Agent va yeu cau nhap file nay tu inbox.")
    except Exception as exc:
        print(f"[LOI EXPORT HANDOFF] {exc}", file=sys.stderr)
        sys.exit(1)