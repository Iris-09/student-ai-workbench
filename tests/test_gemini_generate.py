import os
import time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types, errors

# Đọc biến môi trường từ file .env cùng thư mục
load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError("Khong tim thay GOOGLE_API_KEY trong file .env")

# 3 model ứng viên Free Tier phù hợp nhất cho M1
CANDIDATE_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
]

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(
        timeout=30_000,
        retry_options=types.HttpRetryOptions(attempts=2),
    ),
)

def test_one_model(model_name: str) -> None:
    print(f"\n=== Dang test: {model_name} ===")
    called_tool_args = {}

    # Hàm giả lập 1 tool của Student Agent để xem model có biết gọi tool không
    def demo_create_task(workspace_id: str, title: str, priority: str) -> dict:
        """Tao cong viec moi cho mot workspace cu the."""
        called_tool_args["workspace_id"] = workspace_id
        called_tool_args["title"] = title
        called_tool_args["priority"] = priority
        return {"status": "ok", "saved_task": title}

    prompt = (
        "Them task 'Hoan thanh AR Overlay' voi muc uu tien 'high' "
        "vao workspace 'proj_smart_photobooth', sau do xac nhan ngan gon bang tieng Viet."
    )

    start = time.perf_counter()
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[demo_create_task],
                temperature=0.0,
            ),
        )
        elapsed = time.perf_counter() - start
        tool_ok = (
            called_tool_args.get("workspace_id") == "proj_smart_photobooth"
            and called_tool_args.get("priority") == "high"
        )
        print(f"  Trang thai    : THANH CONG ({elapsed:.2f} giay)")
        print(f"  Goi Tool dung : {'CO' if tool_ok else 'CHUA DUNG'} -> {called_tool_args}")
        print(f"  Phan hoi      : {(response.text or '').strip()}")
    except errors.APIError as e:
        print(f"  Trang thai    : LOI API (Code {e.code}) - {e.message}")
    except Exception as e:
        print(f"  Trang thai    : LOI KHAC - {e}")

if __name__ == "__main__":
    print("Bat dau kiem thu 3 model ung vien cho Student Agent (Tool Calling + Tieng Viet)...")
    for model in CANDIDATE_MODELS:
        test_one_model(model)
    print("\nHoan tat kiem thu.")