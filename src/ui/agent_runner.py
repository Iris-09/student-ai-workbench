from __future__ import annotations

import asyncio
from typing import Any

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.agents.student_agent.agent import root_agent as student_agent
from src.agents.subject_agent.agent import root_agent as subject_agent

AGENT_REGISTRY = {
    "student_agent": {
        "label": "Student Agent (Điều phối & Lập lịch — 3.5-flash-lite)",
        "agent": student_agent,
        "app_name": "workbench_student_ui",
    },
    "subject_agent": {
        "label": "Subject Agent (Học môn chuyên ngành — Auto-Fallback)",
        "agent": subject_agent,
        "app_name": "workbench_subject_ui",
    },
}


class WorkbenchAgentClient:
    """Quan ly ADK Runner va dong bo phien chat voi lich su SQLite."""

    def __init__(self, agent_key: str) -> None:
        if agent_key not in AGENT_REGISTRY:
            raise ValueError(f"Agent không hợp lệ: {agent_key}")
        spec = AGENT_REGISTRY[agent_key]
        self.agent_key = agent_key
        self.app_name = spec["app_name"]
        self.user_id = "local_student"
        self.session_service = InMemorySessionService()
        self.runner = Runner(
            agent=spec["agent"],
            app_name=self.app_name,
            session_service=self.session_service,
        )
        self._initialized_sessions: set[str] = set()

    def _build_restored_prompt(
        self,
        user_text: str,
        prior_messages: list[dict[str, Any]],
    ) -> str:
        """Nap lai tom tat 6 tin nhan gan nhat khi mo lai phien cu sau khi khoi dong lai app."""
        if not prior_messages:
            return user_text
        recent = prior_messages[-6:]
        lines = [
            "[Ngữ cảnh hội thoại trước đó trong cùng phiên chat này để bạn tiếp nối tự nhiên:]"
        ]
        for m in recent:
            who = "Người dùng" if m.get("role") == "user" else "Trợ lý"
            snippet = (m.get("content") or "").strip()
            if len(snippet) > 500:
                snippet = snippet[:500] + "..."
            lines.append(f"- {who}: {snippet}")
        lines.append("\n[Tin nhắn mới nhất của người dùng:]\n" + user_text)
        return "\n".join(lines)

    def send_message(
        self,
        session_id: str,
        user_text: str,
        prior_messages: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Gui tin nhan den Agent theo dung session_id va tra ve phan hoi + danh sach tool."""
        return asyncio.run(self._send_async(session_id, user_text, prior_messages or []))

    async def _send_async(
        self,
        session_id: str,
        user_text: str,
        prior_messages: list[dict[str, Any]],
    ) -> dict[str, Any]:
        text_to_send = user_text
        if session_id not in self._initialized_sessions:
            await self.session_service.create_session(
                app_name=self.app_name,
                user_id=self.user_id,
                session_id=session_id,
            )
            self._initialized_sessions.add(session_id)
            if prior_messages:
                text_to_send = self._build_restored_prompt(user_text, prior_messages)

        content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=text_to_send)],
        )
        final_chunks: list[str] = []
        called_tools: list[str] = []

        async for event in self.runner.run_async(
            user_id=self.user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "function_call", None):
                        fn_name = getattr(part.function_call, "name", None)
                        if fn_name:
                            called_tools.append(fn_name)
                    if event.is_final_response() and getattr(part, "text", None):
                        final_chunks.append(part.text)

        reply_text = "\n".join(final_chunks).strip()
        if not reply_text:
            reply_text = "(Agent đã hoàn tất xử lý nhưng không trả về nội dung văn bản.)"

        return {
            "reply": reply_text,
            "tools_used": called_tools,
        }