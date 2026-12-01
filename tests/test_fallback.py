import asyncio
from google.adk.models.llm_request import LlmRequest
from google.genai import types

import src.config  # Nap bien moi truong .env
from src.llm.fallback_model import build_fallback_llm


async def main() -> None:
    chain = [
        "model-gia-lap-404",
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.5-flash-lite",
    ]
    llm = build_fallback_llm(chain)
    req = LlmRequest(
        contents=[
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text="Chào bạn, hãy trả lời ngắn gọn đúng 1 câu bằng tiếng Việt."
                    )
                ],
            )
        ]
    )

    print("Dang kiem thu chuoi fallback:", chain)
    async for resp in llm.generate_content_async(req):
        if resp.content and resp.content.parts:
            texts = [p.text for p in resp.content.parts if p.text]
            if texts:
                print("Phan hoi:", "".join(texts).strip())


if __name__ == "__main__":
    asyncio.run(main())