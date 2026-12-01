from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from src.config import APP_TZ, HANDOFF_INBOX_DIR, WORKSPACES_DIR, now_iso
from src.db.connection import db_session
from src.handoff.schema import ProjectUpdateReport
from src.services.workspace_service import (
    ConfirmationRequiredError,
    ValidationError,
    get_workspace,
    log_audit,
)

SUPPORTED_SOURCE_EXTENSIONS = (".pdf", ".md", ".txt", ".csv", ".json")
VALID_MASTERY_STATUSES = ("not_started", "reading", "practicing", "reviewed", "mastered")
MAX_READ_CHARS = 15_000


def _get_subject_workspace_dir(
    workspace_id: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> tuple[dict[str, Any], Path]:
    """
    Kiem tra workspace_id phai ton tai, co type='subject' va tra ve thu muc goc cua mon hoc.
    """
    ws = get_workspace(workspace_id, db_path=db_path)
    if ws["type"] != "subject":
        raise ValidationError(
            f"Workspace '{ws['id']}' có loại '{ws['type']}', không phải Subject Workspace (type='subject')."
        )

    if workspaces_root is not None:
        base_root = workspaces_root.resolve()
        ws_dir = (base_root / ws["id"]).resolve()
        if not ws_dir.is_relative_to(base_root):
            raise ValidationError("Đường dẫn Subject Workspace không hợp lệ.")
    elif ws.get("workspace_location"):
        ws_dir = Path(ws["workspace_location"]).resolve()
    else:
        base_root = WORKSPACES_DIR.resolve()
        ws_dir = (base_root / ws["id"]).resolve()

    if not ws_dir.exists() or not ws_dir.is_dir():
        raise ValidationError(
            f"Thư mục của workspace '{ws['id']}' chưa tồn tại tại '{ws_dir}'. "
            "Hãy khởi tạo bằng subject_template trước."
        )

    return ws, ws_dir


def _resolve_safe_subpath(ws_dir: Path, subdir_name: str, relative_file: str) -> Path:
    """Khoa duong dan: chi cho phep truy cap file ben trong thu muc con (vd: sources, confirmed_notes)."""
    cleaned = (relative_file or "").strip()
    if not cleaned:
        raise ValidationError("Tên file không được để trống.")

    allowed_root = (ws_dir / subdir_name).resolve()
    target = (allowed_root / cleaned).resolve()

    if not target.is_relative_to(allowed_root) or target == allowed_root:
        raise ValidationError(
            f"Từ chối truy cập: đường dẫn '{relative_file}' vượt ra ngoài thư mục '{subdir_name}/'."
        )
    return target


def _slugify_filename(title: str) -> str:
    """Chuyen tieu de ghi chu thanh ten file .md an toan tren Windows."""
    ascii_like = re.sub(r"[^a-zA-Z0-9_-]+", "_", title.strip().lower()).strip("_")
    if not ascii_like:
        ascii_like = f"note_{datetime.now(APP_TZ).strftime('%Y%m%d_%H%M%S')}"
    return f"{ascii_like[:60]}.md"


def get_subject_context(
    workspace_id: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Nap ngu canh nen cua 1 Subject Workspace khi mo session moi:
    subject_profile.json, instructions.md, danh sach file nguon, chi muc confirmed_notes va study_progress.
    """
    ws, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )

    profile_path = ws_dir / "subject_profile.json"
    instructions_path = ws_dir / "instructions.md"

    profile = (
        json.loads(profile_path.read_text(encoding="utf-8"))
        if profile_path.exists()
        else {"workspace_id": ws["id"], "subject_name": ws["name"]}
    )
    instructions = (
        instructions_path.read_text(encoding="utf-8")
        if instructions_path.exists()
        else ""
    )

    sources_dir = ws_dir / "sources"
    source_files = (
        sorted(
            f.name
            for f in sources_dir.iterdir()
            if f.is_file() and f.suffix.lower() in SUPPORTED_SOURCE_EXTENSIONS
        )
        if sources_dir.exists()
        else []
    )

    notes_dir = ws_dir / "confirmed_notes"
    confirmed_notes = (
        sorted(f.name for f in notes_dir.glob("*.md") if f.is_file())
        if notes_dir.exists()
        else []
    )

    progress_rows = get_study_progress(ws["id"], db_path=db_path)

    return {
        "workspace_id": ws["id"],
        "workspace_name": ws["name"],
        "profile": profile,
        "instructions": instructions,
        "available_sources": source_files,
        "confirmed_notes_index": confirmed_notes,
        "study_progress": progress_rows,
    }


def configure_subject_workspace(
    workspace_id: str,
    subject_name: str,
    course_code: str | None = None,
    semester: str | None = None,
    textbooks: list[str] | None = None,
    chapters: list[str] | None = None,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Cau hinh hoac doi ten mon hoc cho Subject Workspace khi bat dau hoc,
    dong thoi dong bo ten moi vao bang workspaces trong workbench.db.
    """
    ws, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    cleaned_name = (subject_name or "").strip()
    if not cleaned_name:
        raise ValidationError("subject_name không được để trống.")

    profile_path = ws_dir / "subject_profile.json"
    profile = (
        json.loads(profile_path.read_text(encoding="utf-8"))
        if profile_path.exists()
        else {"workspace_id": ws["id"]}
    )

    profile["workspace_id"] = ws["id"]
    profile["subject_name"] = cleaned_name
    if course_code is not None:
        profile["course_code"] = course_code.strip()
    if semester is not None:
        profile["semester"] = semester.strip()
    if textbooks is not None:
        profile["textbooks"] = [t.strip() for t in textbooks if t and t.strip()]
    if chapters is not None:
        profile["chapters"] = [c.strip() for c in chapters if c and c.strip()]

    profile_path.write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    timestamp = now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE workspaces
            SET name = ?, description = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                cleaned_name,
                f"Workspace học tập chuyên biệt cho môn {cleaned_name}.",
                timestamp,
                ws["id"],
            ),
        )
        log_audit(
            conn,
            actor="subject_agent",
            action="subject.configure_profile",
            workspace_id=ws["id"],
            approved_by_user=True,
            details={"subject_name": cleaned_name, "course_code": profile.get("course_code")},
        )

    return profile


def list_source_documents(
    workspace_id: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Liet ke cac tai lieu hoc tap hop le trong thu muc sources/ cua mon hoc."""
    _, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    sources_dir = ws_dir / "sources"
    if not sources_dir.exists():
        return []

    docs: list[dict[str, Any]] = []
    for f in sorted(sources_dir.iterdir()):
        if not f.is_file() or f.suffix.lower() not in SUPPORTED_SOURCE_EXTENSIONS:
            continue
        info: dict[str, Any] = {
            "filename": f.name,
            "extension": f.suffix.lower(),
            "size_kb": round(f.stat().st_size / 1024, 2),
        }
        if f.suffix.lower() == ".pdf":
            try:
                reader = PdfReader(str(f))
                info["total_pages"] = len(reader.pages)
            except Exception:
                info["total_pages"] = None
        docs.append(info)
    return docs


def read_source_document(
    workspace_id: str,
    filename: str,
    start_page: int = 1,
    end_page: int | None = None,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Doc noi dung tai lieu trong sources/ cua mon hoc.
    - Voi PDF: doc theo khoang trang [start_page..end_page] (mac dinh 5 trang/lan) kem so trang de trich dan.
    - Voi MD/TXT/CSV/JSON: doc van ban truc tiep (cat gon neu vuot MAX_READ_CHARS).
    """
    ws, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    target = _resolve_safe_subpath(ws_dir, "sources", filename)
    if not target.exists() or not target.is_file():
        raise ValidationError(
            f"Không tìm thấy tài liệu '{filename}' trong sources/ của '{ws['id']}'."
        )

    ext = target.suffix.lower()
    if ext not in SUPPORTED_SOURCE_EXTENSIONS:
        raise ValidationError(
            f"Định dạng '{ext}' chưa được hỗ trợ đọc trực tiếp. "
            f"Chỉ hỗ trợ: {', '.join(SUPPORTED_SOURCE_EXTENSIONS)}."
        )

    if ext == ".pdf":
        if start_page < 1:
            raise ValidationError("start_page phải lớn hơn hoặc bằng 1.")
        reader = PdfReader(str(target))
        total_pages = len(reader.pages)
        if total_pages == 0:
            return {
                "workspace_id": ws["id"],
                "filename": target.name,
                "total_pages": 0,
                "content": "",
                "truncated": False,
            }

        actual_start = min(start_page, total_pages)
        actual_end = min(end_page or (actual_start + 4), total_pages)
        if actual_end < actual_start:
            raise ValidationError("end_page phải lớn hơn hoặc bằng start_page.")

        chunks: list[str] = []
        total_chars = 0
        truncated = False
        last_page_read = actual_start

        for page_num in range(actual_start, actual_end + 1):
            page_text = (reader.pages[page_num - 1].extract_text() or "").strip()
            block = f"--- [Nguồn: {target.name} | Trang {page_num}/{total_pages}] ---\n{page_text}"
            if total_chars + len(block) > MAX_READ_CHARS and chunks:
                truncated = True
                break
            chunks.append(block)
            total_chars += len(block)
            last_page_read = page_num

        return {
            "workspace_id": ws["id"],
            "filename": target.name,
            "total_pages": total_pages,
            "pages_read": f"{actual_start}-{last_page_read}",
            "truncated": truncated,
            "content": "\n\n".join(chunks),
        }

    # Cac file van ban (.md, .txt, .csv, .json)
    raw_text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(raw_text) > MAX_READ_CHARS
    return {
        "workspace_id": ws["id"],
        "filename": target.name,
        "truncated": truncated,
        "content": raw_text[:MAX_READ_CHARS],
    }


def search_source_documents(
    workspace_id: str,
    keyword: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Tim kiem tu khoa trong toan bo tai lieu sources/ cua mon hoc de xac dinh file va so trang lien quan."""
    _, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    term = (keyword or "").strip().lower()
    if not term:
        raise ValidationError("Từ khóa tìm kiếm không được để trống.")

    sources_dir = ws_dir / "sources"
    if not sources_dir.exists():
        return []

    matches: list[dict[str, Any]] = []
    for f in sorted(sources_dir.iterdir()):
        if not f.is_file() or f.suffix.lower() not in SUPPORTED_SOURCE_EXTENSIONS:
            continue

        if f.suffix.lower() == ".pdf":
            reader = PdfReader(str(f))
            for idx, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                pos = text.lower().find(term)
                if pos != -1:
                    snippet = text[max(0, pos - 120) : min(len(text), pos + 220)].replace("\n", " ")
                    matches.append({"filename": f.name, "page": idx, "snippet": snippet.strip()})
        else:
            text = f.read_text(encoding="utf-8", errors="replace")
            pos = text.lower().find(term)
            if pos != -1:
                snippet = text[max(0, pos - 120) : min(len(text), pos + 220)].replace("\n", " ")
                matches.append({"filename": f.name, "page": None, "snippet": snippet.strip()})

    return matches[:15]


def list_confirmed_notes(
    workspace_id: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> list[str]:
    """Liet ke cac file ghi chu da xac nhan trong confirmed_notes/."""
    _, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    notes_dir = ws_dir / "confirmed_notes"
    if not notes_dir.exists():
        return []
    return sorted(f.name for f in notes_dir.glob("*.md") if f.is_file())


def read_confirmed_note(
    workspace_id: str,
    filename: str,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Doc noi dung 1 file ghi chu trong confirmed_notes/."""
    ws, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    target = _resolve_safe_subpath(ws_dir, "confirmed_notes", filename)
    if not target.exists() or not target.is_file():
        raise ValidationError(f"Không tìm thấy ghi chú '{filename}' trong confirmed_notes/.")
    return {
        "workspace_id": ws["id"],
        "filename": target.name,
        "content": target.read_text(encoding="utf-8"),
    }


def save_confirmed_note(
    workspace_id: str,
    title: str,
    content: str,
    source_citation: str,
    confirmed_by_user: bool = False,
    filename: str | None = None,
    workspaces_root: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Luu kien thuc da xac nhan vao confirmed_notes/.
    Bat buoc confirmed_by_user=True (Human-in-the-loop) va ghi ro trich dan nguon.
    """
    ws, ws_dir = _get_subject_workspace_dir(
        workspace_id, workspaces_root=workspaces_root, db_path=db_path
    )
    if not confirmed_by_user:
        raise ConfirmationRequiredError(
            "Chỉ được lưu vào confirmed_notes/ sau khi người dùng xác nhận nội dung ghi chú này."
        )

    cleaned_title = (title or "").strip()
    cleaned_content = (content or "").strip()
    cleaned_citation = (source_citation or "").strip()

    if not cleaned_title or not cleaned_content:
        raise ValidationError("Tiêu đề và nội dung ghi chú không được để trống.")
    if not cleaned_citation:
        raise ValidationError("Phải ghi rõ nguồn trích dẫn (source_citation) cho ghi chú xác nhận.")

    chosen_name = filename.strip() if (filename and filename.strip()) else _slugify_filename(cleaned_title)
    if not chosen_name.lower().endswith(".md"):
        chosen_name = f"{chosen_name}.md"

    target = _resolve_safe_subpath(ws_dir, "confirmed_notes", chosen_name)
    target.parent.mkdir(parents=True, exist_ok=True)

    markdown_body = (
        f"# {cleaned_title}\n\n"
        f"- **Workspace:** `{ws['id']}`\n"
        f"- **Nguồn trích dẫn:** {cleaned_citation}\n"
        f"- **Xác nhận lúc:** {now_iso()}\n\n"
        f"---\n\n"
        f"{cleaned_content}\n"
    )
    target.write_text(markdown_body, encoding="utf-8")

    with db_session(db_path) as conn:
        log_audit(
            conn,
            actor="subject_agent",
            action="subject.save_confirmed_note",
            workspace_id=ws["id"],
            approved_by_user=True,
            details={"filename": target.name, "title": cleaned_title},
        )

    return {
        "workspace_id": ws["id"],
        "filename": target.name,
        "path": str(target),
        "title": cleaned_title,
    }


def upsert_chapter_progress(
    workspace_id: str,
    chapter_code: str,
    chapter_title: str,
    mastery_status: str = "reading",
    weak_points: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Cap nhat hoac them moi tien do hoc tap cua 1 chuong vao bang study_progress."""
    ws = get_workspace(workspace_id, db_path=db_path)
    if ws["type"] != "subject":
        raise ValidationError(f"Workspace '{ws['id']}' không phải Subject Workspace.")

    code = (chapter_code or "").strip().upper()
    title = (chapter_title or "").strip()
    status = (mastery_status or "").strip().lower()

    if not code or not title:
        raise ValidationError("chapter_code và chapter_title không được để trống.")
    if status not in VALID_MASTERY_STATUSES:
        raise ValidationError(
            f"Trạng thái học '{mastery_status}' không hợp lệ. "
            f"Chỉ chấp nhận: {', '.join(VALID_MASTERY_STATUSES)}."
        )

    timestamp = now_iso()
    cleaned_weak = weak_points.strip() if isinstance(weak_points, str) and weak_points.strip() else None

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO study_progress (
                workspace_id, chapter_code, chapter_title, mastery_status,
                weak_points, last_studied_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(workspace_id, chapter_code) DO UPDATE SET
                chapter_title = excluded.chapter_title,
                mastery_status = excluded.mastery_status,
                weak_points = excluded.weak_points,
                last_studied_at = excluded.last_studied_at,
                updated_at = excluded.updated_at
            """,
            (ws["id"], code, title, status, cleaned_weak, timestamp, timestamp),
        )
        row = conn.execute(
            "SELECT * FROM study_progress WHERE workspace_id = ? AND chapter_code = ?",
            (ws["id"], code),
        ).fetchone()
        return dict(row)


def get_study_progress(
    workspace_id: str,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Lay danh sach tien do tat ca cac chuong cua 1 Subject Workspace."""
    ws = get_workspace(workspace_id, db_path=db_path)
    if ws["type"] != "subject":
        raise ValidationError(f"Workspace '{ws['id']}' không phải Subject Workspace.")

    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT chapter_code, chapter_title, mastery_status, weak_points, last_studied_at, updated_at
            FROM study_progress
            WHERE workspace_id = ?
            ORDER BY chapter_code ASC
            """,
            (ws["id"],),
        ).fetchall()
        return [dict(r) for r in rows]


def export_study_progress_handoff(
    workspace_id: str,
    milestone: str,
    status: str = "in_progress",
    completed_tasks: list[str] | None = None,
    next_actions: list[str] | None = None,
    progress_percent: int | None = None,
    inbox_dir: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """
    Xuat bao cao tien do hoc tap dat chuan ProjectUpdateReport (M2) vao data/handoff/inbox/
    de Student Agent nhap va xep lich on tap.
    """
    ws = get_workspace(workspace_id, db_path=db_path)
    if ws["type"] != "subject":
        raise ValidationError(f"Workspace '{ws['id']}' không phải Subject Workspace.")

    progress_rows = get_study_progress(ws["id"], db_path=db_path)
    blockers = [
        f"{r['chapter_code']} ({r['chapter_title']}): {r['weak_points']}"
        for r in progress_rows
        if r.get("weak_points")
    ]

    stamp = datetime.now(APP_TZ).strftime("%Y%m%d_%H%M%S")
    report_id = f"rep_{ws['id']}_{stamp}"

    report = ProjectUpdateReport(
        schema_version="1.0",
        report_id=report_id,
        workspace_id=ws["id"],
        project_name=ws["name"],
        source_agent="subject_agent",
        updated_at=now_iso(),
        milestone=milestone,
        status=status,  # type: ignore[arg-type]
        progress_percent=progress_percent,
        completed_tasks=completed_tasks or [],
        next_actions=next_actions or [],  # type: ignore[arg-type]
        blockers=blockers,
        relevant_decisions=[],
    )

    target_dir = (inbox_dir or HANDOFF_INBOX_DIR).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    out_file = target_dir / f"{report_id}.json"
    out_file.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    return {
        "report_id": report.report_id,
        "workspace_id": ws["id"],
        "exported_file": str(out_file),
        "blockers_included": len(blockers),
    }