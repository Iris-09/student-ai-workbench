from __future__ import annotations

import logging
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.google_llm import Gemini
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import errors as genai_errors
from pydantic import Field

logger = logging.getLogger(__name__)

# Cac ma loi HTTP cho phep tu dong chuyen sang model du phong
FALLBACK_HTTP_CODES = {404, 429, 500, 502, 503, 504}
FALLBACK_KEYWORDS = (
    "503",
    "429",
    "404",
    "UNAVAILABLE",
    "RESOURCE_EXHAUSTED",
    "NOT_FOUND",
    "OVERLOADED",
    "HIGH DEMAND",
)


def _is_fallback_error(exc: Exception) -> bool:
    """Kiem tra xem loi co thuoc nhom qua tai / het quota / chua ho tro de chuyen model hay khong."""
    if isinstance(exc, genai_errors.APIError):
        if getattr(exc, "code", None) in FALLBACK_HTTP_CODES:
            return True
    msg = str(exc).upper()
    return any(keyword in msg for keyword in FALLBACK_KEYWORDS)


class FallbackGemini(BaseLlm):
    """Lop boc Gemini cho Google ADK: tu dong ha cap theo danh sach fallback_models khi gap loi."""

    fallback_models: list[str] = Field(default_factory=list)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        candidates = self.fallback_models or [self.model]
        last_error: Exception | None = None

        for idx, model_name in enumerate(candidates):
            backend_llm = Gemini(model=model_name)
            # Ep request su dung dung ten model ung vien hien tai
            req = llm_request.model_copy(update={"model": model_name})
            yielded_any = False

            try:
                async for response in backend_llm.generate_content_async(req, stream=stream):
                    yielded_any = True
                    yield response
                if idx > 0:
                    print(f"[LLM Fallback] Da chuyen thanh cong sang model: {model_name}")
                return
            except Exception as exc:
                last_error = exc
                has_next = idx < len(candidates) - 1
                if not yielded_any and has_next and _is_fallback_error(exc):
                    next_model = candidates[idx + 1]
                    print(
                        f"[LLM Fallback] Model '{model_name}' gap loi ({type(exc).__name__}). "
                        f"Tu dong chuyen sang '{next_model}'..."
                    )
                    logger.warning(
                        "Model %s failed (%s). Falling back to %s",
                        model_name,
                        exc,
                        next_model,
                    )
                    continue
                raise

        if last_error is not None:
            raise last_error


def build_fallback_llm(models: list[str]) -> FallbackGemini:
    """Khoi tao doi tuong FallbackGemini tu danh sach model da sap xep theo ranking."""
    cleaned = [m.strip() for m in models if m and m.strip()]
    if not cleaned:
        raise ValueError("Danh sách fallback models không được để trống.")
    return FallbackGemini(model=cleaned[0], fallback_models=cleaned)