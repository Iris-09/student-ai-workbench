from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from src.services import subject_service

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
INDEX_ROOT = PROJECT_ROOT / "data" / "subject_index"


def _workspace_index_dir(workspace_id: str) -> Path:
    d = INDEX_ROOT / workspace_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe_stem(filename: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", filename).strip("_") or "doc"


def _resolve_source_files(workspace_id: str) -> list[Path]:
    """Tim danh sach file tai lieu goc trong thu muc sources cua mon hoc."""
    docs = subject_service.list_source_documents(workspace_id)
    found: list[Path] = []

    for doc in docs:
        p = doc.get("path") or doc.get("file_path")
        if p and Path(p).is_file():
            found.append(Path(p))

    if found:
        return sorted(found, key=lambda x: x.name.lower())

    candidates = [
        PROJECT_ROOT / "data" / "workspaces" / workspace_id / "sources",
        PROJECT_ROOT / "data" / "subjects" / workspace_id / "sources",
    ]
    for folder in candidates:
        if folder.is_dir():
            files = [
                f
                for f in folder.iterdir()
                if f.is_file() and f.suffix.lower() in {".pdf", ".md", ".txt"}
            ]
            if files:
                return sorted(files, key=lambda x: x.name.lower())

    return []


def _clean_line(text: str, max_len: int = 140) -> str:
    s = re.sub(r"\s+", " ", (text or "").strip())
    return s[:max_len] + ("…" if len(s) > max_len else "")


def _extract_pdf_pages(path: Path) -> list[str]:
    if PdfReader is None:
        return ["(pypdf chưa được cài đặt để đọc nội dung PDF)"]
    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return pages


def _build_single_file_index(path: Path, idx_dir: Path) -> dict[str, Any]:
    stat = path.stat()
    ext = path.suffix.lower()
    overview_name = f"{_safe_stem(path.name)}.overview.md"
    overview_path = idx_dir / overview_name

    if ext == ".pdf":
        pages = _extract_pdf_pages(path)
        unit_count = len(pages)
        unit_label = "pages"

        # Tao L0 tu trang dau tien co chu
        first_snippet = ""
        l1_lines = [f"# L1 Overview: {path.name}", f"- Total pages: {unit_count}", ""]
        for i, raw in enumerate(pages, start=1):
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            head = _clean_line(" | ".join(lines[:2]), 150) if lines else "(Trang ảnh / không có text)"
            if not first_snippet and lines:
                first_snippet = _clean_line(" ".join(lines[:4]), 220)
            l1_lines.append(f"- **Page {i}:** {head}")

        abstract = first_snippet or f"PDF document ({unit_count} pages, no selectable text)."
        overview_path.write_text("\n".join(l1_lines) + "\n", encoding="utf-8")

    else:
        raw_text = path.read_text(encoding="utf-8", errors="ignore")
        all_lines = raw_text.splitlines()
        unit_count = len(all_lines)
        unit_label = "lines"

        headings: list[str] = []
        non_empty: list[str] = []
        for ln_no, ln in enumerate(all_lines, start=1):
            s = ln.strip()
            if not s:
                continue
            if len(non_empty) < 4:
                non_empty.append(s)
            if s.startswith("#") or (len(s) <= 80 and s.endswith(":")):
                headings.append(f"- **Line {ln_no}:** {_clean_line(s.lstrip('# '), 130)}")

        l1_lines = [f"# L1 Overview: {path.name}", f"- Total lines: {unit_count}", ""]
        if headings:
            l1_lines.extend(headings[:80])
        else:
            step = 40
            for start in range(0, unit_count, step):
                chunk = [x.strip() for x in all_lines[start : start + step] if x.strip()]
                preview = _clean_line(" ".join(chunk[:2]), 150) if chunk else "(empty)"
                l1_lines.append(f"- **Lines {start + 1}–{min(start + step, unit_count)}:** {preview}")

        abstract = _clean_line(" ".join(non_empty), 220) or f"Text document ({unit_count} lines)."
        overview_path.write_text("\n".join(l1_lines) + "\n", encoding="utf-8")

    return {
        "filename": path.name,
        "path": str(path),
        "ext": ext,
        "size_bytes": stat.st_size,
        "mtime": int(stat.st_mtime),
        "unit_count": unit_count,
        "unit_label": unit_label,
        "l0_abstract": abstract,
        "l1_file": overview_name,
        "indexed_at": datetime.now().isoformat(timespec="seconds"),
    }


def sync_subject_index(workspace_id: str, force: bool = False) -> dict[str, Any]:
    """Dong bo chi muc L0/L1 cho toan bo tai lieu trong mot mon hoc."""
    idx_dir = _workspace_index_dir(workspace_id)
    meta_path = idx_dir / "index.json"
    abstract_path = idx_dir / ".abstract.md"

    old_map: dict[str, dict[str, Any]] = {}
    if meta_path.exists() and not force:
        try:
            old_data = json.loads(meta_path.read_text(encoding="utf-8"))
            for item in old_data.get("files", []):
                old_map[item["filename"]] = item
        except Exception:
            old_map = {}

    source_files = _resolve_source_files(workspace_id)
    new_items: list[dict[str, Any]] = []
    active_l1_files: set[str] = set()

    for path in source_files:
        stat = path.stat()
        prev = old_map.get(path.name)
        if (
            not force
            and prev
            and prev.get("mtime") == int(stat.st_mtime)
            and prev.get("size_bytes") == stat.st_size
            and (idx_dir / prev.get("l1_file", "")).exists()
        ):
            item = prev
        else:
            item = _build_single_file_index(path, idx_dir)
        new_items.append(item)
        active_l1_files.add(item["l1_file"])

    # Don dep file L1 cua cac tai lieu da bi xoa
    for f in idx_dir.glob("*.overview.md"):
        if f.name not in active_l1_files:
            f.unlink(missing_ok=True)

    payload = {
        "workspace_id": workspace_id,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "file_count": len(new_items),
        "files": new_items,
    }
    meta_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # Ghi file .abstract.md (L0 tong hop cho ca mon hoc)
    abs_lines = [f"# L0 Subject Abstract ({workspace_id})", ""]
    if not new_items:
        abs_lines.append("No source documents indexed yet.")
    else:
        for it in new_items:
            abs_lines.append(
                f"- **`{it['filename']}`** ({it['unit_count']} {it['unit_label']}): {it['l0_abstract']}"
            )
    abstract_path.write_text("\n".join(abs_lines) + "\n", encoding="utf-8")
    return payload


def get_l0_index(workspace_id: str) -> dict[str, Any]:
    """Lay chi muc L0 (tu dong dong bo neu co file moi)."""
    return sync_subject_index(workspace_id, force=False)


def get_l1_overview(workspace_id: str, filename: str) -> str:
    """Doc muc luc L1 cua mot tai lieu cu the."""
    idx = sync_subject_index(workspace_id, force=False)
    idx_dir = _workspace_index_dir(workspace_id)
    for it in idx["files"]:
        if it["filename"] == filename:
            ov_path = idx_dir / it["l1_file"]
            if ov_path.exists():
                return ov_path.read_text(encoding="utf-8")
    return f"Không tìm thấy chỉ mục L1 cho `{filename}`."


def read_l2_slice(
    workspace_id: str,
    filename: str,
    start_unit: int = 1,
    end_unit: int = 3,
) -> dict[str, Any]:
    """Doc chi tiet tang L2 theo khoang trang (PDF) hoac khoang dong (MD/TXT)."""
    idx = sync_subject_index(workspace_id, force=False)
    target = next((it for it in idx["files"] if it["filename"] == filename), None)
    if not target:
        return {"error": f"Document '{filename}' not found in workspace '{workspace_id}'."}

    path = Path(target["path"])
    if not path.exists():
        return {"error": f"File '{filename}' no longer exists on disk."}

    start_u = max(1, int(start_unit))
    end_u = max(start_u, int(end_unit))

    if path.suffix.lower() == ".pdf":
        pages = _extract_pdf_pages(path)
        total = len(pages)
        end_u = min(end_u, start_u + 5, total)  # Gioi han toi da 6 trang/lan de tiet kiem token
        chunks = [f"--- [Page {p}/{total}] ---\n{pages[p - 1].strip()}" for p in range(start_u, end_u + 1)]
        return {
            "filename": filename,
            "unit_label": "pages",
            "range": f"{start_u}-{end_u}/{total}",
            "content": "\n\n".join(chunks),
        }

    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    total = len(lines)
    end_u = min(end_u, start_u + 199, total)  # Gioi han toi da 200 dong/lan
    sliced = "\n".join(f"{i}: {lines[i - 1]}" for i in range(start_u, end_u + 1))
    return {
        "filename": filename,
        "unit_label": "lines",
        "range": f"{start_u}-{end_u}/{total}",
        "content": sliced,
    }


def search_subject_sources(workspace_id: str, query: str, max_hits: int = 8) -> list[dict[str, Any]]:
    """Tim kiem tu khoa trong toan bo tai lieu cua mon hoc va tra ve trich dan kem so trang/dong."""
    q = (query or "").strip().lower()
    if not q:
        return []

    idx = sync_subject_index(workspace_id, force=False)
    hits: list[dict[str, Any]] = []

    for it in idx["files"]:
        path = Path(it["path"])
        if not path.exists():
            continue

        if path.suffix.lower() == ".pdf":
            pages = _extract_pdf_pages(path)
            for p_no, text in enumerate(pages, start=1):
                low = text.lower()
                pos = low.find(q)
                if pos != -1:
                    snippet = _clean_line(text[max(0, pos - 90) : pos + 220], 260)
                    hits.append(
                        {
                            "filename": it["filename"],
                            "location": f"Page {p_no}",
                            "page": p_no,
                            "snippet": snippet,
                        }
                    )
                    if len(hits) >= max_hits:
                        return hits
        else:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
            for ln_no, ln in enumerate(lines, start=1):
                if q in ln.lower():
                    hits.append(
                        {
                            "filename": it["filename"],
                            "location": f"Line {ln_no}",
                            "line": ln_no,
                            "snippet": _clean_line(ln, 240),
                        }
                    )
                    if len(hits) >= max_hits:
                        return hits

    return hits