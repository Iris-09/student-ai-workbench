from __future__ import annotations

import asyncio
import uuid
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
    """Quan ly ADK Runner va phien chat cho giao dien Streamlit Dashboard."""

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
        self.session_id = self._create_new_session()

    def _create_new_session(self) -> str:
        new_id = f"ui_{self.agent_key}_{uuid.uuid4().hex[:8]}"
        asyncio.run(
            self.session_service.create_session(
                app_name=self.app_name,
                user_id=self.user_id,
                session_id=new_id,
            )
        )
        return new_id

    def reset_session(self) -> str:
        """Tao phien tro chuyen moi hoan toan doc lap."""
        self.session_id = self._create_new_session()
        return self.session_id

    def send_message(self, user_text: str) -> dict[str, Any]:
        """Gui tin nhan den Agent va tra ve phan hoi kem danh sach tool da goi."""
        return asyncio.run(self._send_async(user_text))

    async def _send_async(self, user_text: str) -> dict[str, Any]:
        content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_text)],
        )
        final_chunks: list[str] = []
        called_tools: list[str] = []

        async for event in self.runner.run_async(
            user_id=self.user_id,
            session_id=self.session_id,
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