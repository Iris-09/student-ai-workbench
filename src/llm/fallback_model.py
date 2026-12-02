from __future__ import annotations

import asyncio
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

# Cac loi qua tai tam thoi nen thu lai (retry) truoc khi ha cap model
RETRYABLE_HTTP_CODES = {500, 502, 503, 504}
RETRYABLE_KEYWORDS = ("503", "UNAVAILABLE", "OVERLOADED", "HIGH DEMAND")
RETRY_DELAYS_SECONDS = (1.5, 3.0)


def _is_fallback_error(exc: Exception) -> bool:
    """Kiem tra xem loi co thuoc nhom qua tai / het quota / chua ho tro de chuyen model hay khong."""
    if isinstance(exc, genai_errors.APIError):
        if getattr(exc, "code", None) in FALLBACK_HTTP_CODES:
            return True
    msg = str(exc).upper()
    return any(keyword in msg for keyword in FALLBACK_KEYWORDS)


def _is_transient_503(exc: Exception) -> bool:
    """Kiem tra loi 503 / nghẽn may chu tam thoi de thu lai truoc khi fallback."""
    if isinstance(exc, genai_errors.APIError):
        if getattr(exc, "code", None) in RETRYABLE_HTTP_CODES:
            return True
    msg = str(exc).upper()
    return any(keyword in msg for keyword in RETRYABLE_KEYWORDS)


class FallbackGemini(BaseLlm):
    """Lop boc Gemini cho Google ADK: retry khi 503 tam thoi va tu dong ha cap theo fallback_models."""

    fallback_models: list[str] = Field(default_factory=list)
    retry_delays: tuple[float, ...] = Field(default=RETRY_DELAYS_SECONDS)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        candidates = self.fallback_models or [self.model]
        last_error: Exception | None = None

        for idx, model_name in enumerate(candidates):
            backend_llm = Gemini(model=model_name)
            # Ep request su dung dung ten model ung vien hien tai
            req = llm_request.model_copy(update={"model": model_name})
            has_next = idx < len(candidates) - 1
            max_attempts = len(self.retry_delays) + 1

            for attempt in range(max_attempts):
                yielded_any = False
                try:
                    async for response in backend_llm.generate_content_async(req, stream=stream):
                        yielded_any = True
                        yield response
                    if idx > 0:
                        print(f"[LLM Fallback] Da chuyen thanh cong sang model: {model_name}")
                    elif attempt > 0:
                        print(
                            f"[LLM Retry] Model '{model_name}' phan hoi thanh cong "
                            f"sau lan thu {attempt + 1}."
                        )
                    return
                except Exception as exc:
                    last_error = exc

                    # 1. Thu lai dung model nay neu gap loi 503 tam thoi va chua tra ve du lieu nao
                    if (
                        not yielded_any
                        and _is_transient_503(exc)
                        and attempt < len(self.retry_delays)
                    ):
                        delay = self.retry_delays[attempt]
                        print(
                            f"[LLM Retry] Model '{model_name}' bi 503/qua tai tam thoi. "
                            f"Thu lai lan {attempt + 2}/{max_attempts} sau {delay}s..."
                        )
                        logger.warning(
                            "Model %s transient error (%s). Retrying in %.1fs...",
                            model_name,
                            exc,
                            delay,
                        )
                        await asyncio.sleep(delay)
                        continue

                    # 2. Het luot retry (hoac loi 429/404) -> ha cap sang model du phong tiep theo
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
                        break

                    raise

        if last_error is not None:
            raise last_error


def build_fallback_llm(models: list[str]) -> FallbackGemini:
    """Khoi tao doi tuong FallbackGemini tu danh sach model da sap xep theo ranking."""
    cleaned = [m.strip() for m in models if m and m.strip()]
    if not cleaned:
        raise ValueError("Danh sách fallback models không được để trống.")
    return FallbackGemini(model=cleaned[0], fallback_models=cleaned)