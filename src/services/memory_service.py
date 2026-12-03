from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MEMORY_DIR = PROJECT_ROOT / "data" / "memory"
PROFILE_PATH = MEMORY_DIR / "profile.md"
MEMORIES_PATH = MEMORY_DIR / "memories.json"
PREFS_PATH = MEMORY_DIR / "prefs.json"

DEFAULT_PROFILE_VI = """# Hồ sơ học tập & làm việc

- **Chuyên ngành / Công việc:** (Điền ngành học hoặc vai trò của bạn)
- **Khung giờ tập trung tốt nhất:** (Vd: Sáng 08:00–11:30, Tối 19:30–22:00)
- **Quy tắc lập lịch:** Không xếp lịch học sau 22:30; chừa ít nhất 15–30 phút nghỉ giữa 2 ca.
- **Phong cách trả lời ưa thích:** Ngắn gọn, đi thẳng vào vấn đề, ưu tiên gạch đầu dòng và ví dụ cụ thể.
"""

DEFAULT_PROFILE_EN = """# Study & Work Profile

- **Major / Role:** (Your major or current role)
- **Peak Focus Hours:** (e.g., 08:00–11:30, 19:30–22:00)
- **Scheduling Rules:** No study blocks after 22:30; keep 15–30 min buffer between sessions.
- **Preferred Response Style:** Concise, direct, bullet points with concrete examples.
"""


def _ensure_dir() -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)


def get_profile(lang: str = "vi") -> str:
    """Doc file profile.md; neu chua co hoac van la ban mau mac dinh thi tra ve dung ngon ngu."""
    _ensure_dir()
    target_default = DEFAULT_PROFILE_VI if lang == "vi" else DEFAULT_PROFILE_EN

    if not PROFILE_PATH.exists():
        PROFILE_PATH.write_text(target_default, encoding="utf-8")
        return target_default

    current = PROFILE_PATH.read_text(encoding="utf-8")
    stripped = current.strip()
    if stripped in (DEFAULT_PROFILE_VI.strip(), DEFAULT_PROFILE_EN.strip()):
        if stripped != target_default.strip():
            PROFILE_PATH.write_text(target_default, encoding="utf-8")
        return target_default

    return current


def save_profile(content: str) -> Path:
    """Luu noi dung profile.md."""
    _ensure_dir()
    PROFILE_PATH.write_text(content.strip() + "\n", encoding="utf-8")
    return PROFILE_PATH


def get_prefs() -> dict[str, Any]:
    """Doc cau hinh giao tiep cua Agent (mac dinh focus_mode = False)."""
    _ensure_dir()
    if not PREFS_PATH.exists():
        return {"focus_mode": False}
    try:
        data = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("focus_mode", False)
            return data
    except Exception:
        pass
    return {"focus_mode": False}


def set_focus_mode(enabled: bool) -> dict[str, Any]:
    """Bat/tat che do Focus Mode va luu xuong dia."""
    prefs = get_prefs()
    prefs["focus_mode"] = bool(enabled)
    _ensure_dir()
    PREFS_PATH.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
    return prefs


def list_memories() -> list[dict[str, Any]]:
    """Liet ke danh sach cac ghi nho dai han cua Agent."""
    _ensure_dir()
    if not MEMORIES_PATH.exists():
        return []
    try:
        data = json.loads(MEMORIES_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_memories(items: list[dict[str, Any]]) -> None:
    _ensure_dir()
    MEMORIES_PATH.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def add_memory(content: str, category: str = "general", source: str = "user") -> dict[str, Any]:
    """Them mot ghi nho dai han moi (tranh trung lap noi dung)."""
    text = (content or "").strip()
    if not text:
        raise ValueError("Memory content cannot be empty.")

    items = list_memories()
    for it in items:
        if it.get("content", "").strip().lower() == text.lower():
            return it

    new_item = {
        "id": uuid.uuid4().hex[:8],
        "category": (category or "general").strip().lower(),
        "content": text,
        "source": source,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    items.insert(0, new_item)
    _save_memories(items)
    return new_item


def delete_memory(memory_id: str) -> bool:
    """Xoa mot ghi nho theo ID."""
    items = list_memories()
    kept = [it for it in items if it.get("id") != memory_id]
    if len(kept) == len(items):
        return False
    _save_memories(kept)
    return True


def build_agent_context_block(lang: str = "vi") -> str:
    """Tao khoi ngu canh gon de nap ngam cho Agent o moi luot hoi thoai."""
    parts: list[str] = []

    if PROFILE_PATH.exists():
        profile_txt = PROFILE_PATH.read_text(encoding="utf-8").strip()
        if profile_txt:
            parts.append(f"[USER PROFILE]\n{profile_txt[:1500]}")

    memories = list_memories()[:20]
    if memories:
        mem_lines = "\n".join(f"- ({m.get('category', 'general')}) {m['content']}" for m in memories)
        parts.append(f"[SAVED USER MEMORIES]\n{mem_lines}")

    if get_prefs().get("focus_mode", False):
        if lang == "vi":
            parts.append(
                "[FOCUS MODE - BẮT BUỘC TUÂN THỦ]\n"
                "1. Đưa câu trả lời hoặc hành động cần làm lên câu đầu tiên.\n"
                "2. Đánh số các bước thực hiện; giới hạn tối đa 5 gạch đầu dòng cho mỗi danh sách.\n"
                "3. Ước lượng thời gian bằng số phút cụ thể khi lập kế hoạch.\n"
                "4. Không mở bài rườm rà, không tóm tắt thừa, không dùng câu kết xã giao.\n"
                "5. Kết thúc bằng đúng 1 bước tiếp theo cụ thể."
            )
        else:
            parts.append(
                "[FOCUS MODE - STRICT OUTPUT RULES]\n"
                "1. Lead with the answer or immediate next action.\n"
                "2. Number multi-step tasks; cap lists at 5 items max.\n"
                "3. Use specific time estimates in minutes when planning.\n"
                "4. No preamble, no recap, no filler closers.\n"
                "5. End with one concrete next step."
            )

    return "\n\n".join(parts)


def inject_context_into_prompt(user_text: str, lang: str = "vi") -> str:
    """Ghep ngu canh Profile/Memory/Focus Mode vao prompt gui cho Agent (khong hien trong khung chat)."""
    ctx = build_agent_context_block(lang=lang)
    if not ctx:
        return user_text
    return (
        "<runtime_user_context>\n"
        f"{ctx}\n"
        "</runtime_user_context>\n\n"
        f"User request:\n{user_text}"
    )