import shutil
from pathlib import Path

from src.handoff import handoff_service as hs
from src.registry.subject_template import create_subject_workspace
from src.services import subject_service as ss
from src.services.workspace_service import ConfirmationRequiredError, ValidationError

TMP_ROOT = Path("data/_tmp_subject_test")
TMP_DB = TMP_ROOT / "test_workbench.db"
TMP_WORKSPACES = TMP_ROOT / "workspaces"
TMP_INBOX = TMP_ROOT / "inbox"


def _create_sample_pdf(pdf_path: Path, text: str) -> None:
    """Tao 1 file PDF 1 trang chuan de kiem thu pypdf ma khong can thu vien ngoai."""
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 50 700 Td ({safe_text}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets: list[int] = []
    body = bytearray()
    current = len(header)
    for obj in objs:
        offsets.append(current)
        body.extend(obj)
        current += len(obj)
    xref_pos = current
    xref = [f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))
    trailer = (
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
    ).encode("latin-1")
    pdf_path.write_bytes(header + bytes(body) + b"".join(xref) + trailer)


def run_checks() -> None:
    if TMP_ROOT.exists():
        shutil.rmtree(TMP_ROOT)
    TMP_WORKSPACES.mkdir(parents=True, exist_ok=True)
    TMP_INBOX.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Khoi tao 2 mon hoc rieng biet tu Template de kiem tra co lap
        create_subject_workspace(
            "course_main_subject",
            "Môn học chuyên ngành",
            workspaces_root=TMP_WORKSPACES,
            db_path=TMP_DB,
        )
        create_subject_workspace(
            "course_other_subject",
            "Kiến trúc Máy tính",
            workspaces_root=TMP_WORKSPACES,
            db_path=TMP_DB,
        )

        # 2. Cau hinh ten mon hoc dong cho course_main_subject
        prof = ss.configure_subject_workspace(
            "course_main_subject",
            subject_name="Vi xử lý và Vi điều khiển",
            course_code="CE103",
            semester="HK1 2026-2027",
            chapters=["CH01: Kiến trúc vi xử lý", "CH02: Tập lệnh Assembly"],
            workspaces_root=TMP_WORKSPACES,
            db_path=TMP_DB,
        )
        assert prof["subject_name"] == "Vi xử lý và Vi điều khiển"

        # 3. Nap 1 file PDF & 1 file MD vao sources/ cua course_main_subject
        src_dir = TMP_WORKSPACES / "course_main_subject" / "sources"
        _create_sample_pdf(src_dir / "lecture_ch1.pdf", "Chapter 1: RISC vs CISC architecture")
        (src_dir / "notes_ch2.md").write_text(
            "# Chuong 2: Thanh ghi\nThanh ghi PC luu dia chi lenh tiep theo.", encoding="utf-8"
        )

        docs = ss.list_source_documents(
            "course_main_subject", workspaces_root=TMP_WORKSPACES, db_path=TMP_DB
        )
        assert len(docs) == 2

        pdf_read = ss.read_source_document(
            "course_main_subject",
            "lecture_ch1.pdf",
            start_page=1,
            end_page=1,
            workspaces_root=TMP_WORKSPACES,
            db_path=TMP_DB,
        )
        assert "RISC vs CISC" in pdf_read["content"]
        assert "Trang 1/1" in pdf_read["content"]

        hits = ss.search_source_documents(
            "course_main_subject", "Thanh ghi PC", workspaces_root=TMP_WORKSPACES, db_path=TMP_DB
        )
        assert len(hits) == 1 and hits[0]["filename"] == "notes_ch2.md"

        # 4. Kiem tra Context Isolation: mon khac khong thay tai lieu va bi chan path traversal
        other_docs = ss.list_source_documents(
            "course_other_subject", workspaces_root=TMP_WORKSPACES, db_path=TMP_DB
        )
        assert len(other_docs) == 0

        try:
            ss.read_source_document(
                "course_other_subject",
                "..\\..\\course_main_subject\\sources\\notes_ch2.md",
                workspaces_root=TMP_WORKSPACES,
                db_path=TMP_DB,
            )
            raise AssertionError("Phai chan doc tai lieu tu workspace khac!")
        except ValidationError:
            pass

        # 5. Kiem tra Human-in-the-loop khi luu confirmed_notes
        try:
            ss.save_confirmed_note(
                "course_main_subject",
                title="Tong hop Chuong 2",
                content="PC tro toi lenh tiep theo.",
                source_citation="notes_ch2.md",
                confirmed_by_user=False,
                workspaces_root=TMP_WORKSPACES,
                db_path=TMP_DB,
            )
            raise AssertionError("Phai chan luu confirmed_notes khi chua xac nhan!")
        except ConfirmationRequiredError:
            pass

        saved = ss.save_confirmed_note(
            "course_main_subject",
            title="Tong hop Chuong 2",
            content="PC tro toi lenh tiep theo.",
            source_citation="notes_ch2.md",
            confirmed_by_user=True,
            workspaces_root=TMP_WORKSPACES,
            db_path=TMP_DB,
        )
        assert saved["filename"] == "tong_hop_chuong_2.md"

        # 6. Cap nhat study_progress va xuat Handoff sang Student Agent (M2)
        ss.upsert_chapter_progress(
            "course_main_subject",
            chapter_code="CH01",
            chapter_title="Kiến trúc vi xử lý",
            mastery_status="reviewed",
            weak_points="Chưa nắm chắc cơ chế pipeline hazards",
            db_path=TMP_DB,
        )
        exported = ss.export_study_progress_handoff(
            "course_main_subject",
            milestone="Hoàn thành ôn tập Chương 1",
            status="completed",
            completed_tasks=["Đọc xong slide Chương 1"],
            next_actions=["Làm bài tập Chương 2"],
            inbox_dir=TMP_INBOX,
            db_path=TMP_DB,
        )
        imported = hs.import_project_update_data(
            Path(exported["exported_file"]).read_text(encoding="utf-8"),
            db_path=TMP_DB,
        )
        assert imported["workspace_id"] == "course_main_subject"
        assert len(imported["blockers"]) == 1
        assert len(imported["created_tasks"]) == 1

        print("TAT CA 6 KIEM THU SUBJECT SERVICE (M3) DEU DAT (PASS)!")
    finally:
        if TMP_ROOT.exists():
            shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    run_checks()