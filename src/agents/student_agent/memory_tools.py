from __future__ import annotations

from typing import Any

from src.services import memory_service


def list_user_memories_tool() -> dict[str, Any]:
    """Read the user's saved study/work profile and long-term memories."""
    return {
        "profile": memory_service.get_profile(),
        "memories": memory_service.list_memories(),
        "focus_mode": memory_service.get_prefs().get("focus_mode", False),
    }


def save_user_memory_tool(content: str, category: str = "preference") -> dict[str, Any]:
    """Save a durable user preference, habit, or rule into long-term memory.

    Args:
        content: Short, clear statement to remember (e.g. 'Prefer study blocks in the morning').
        category: One of 'preference', 'schedule', 'study', 'project', 'general'.
    """
    saved = memory_service.add_memory(content=content, category=category, source="agent")
    return {"status": "saved", "memory": saved}