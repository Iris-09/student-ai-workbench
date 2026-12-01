
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    raise RuntimeError("Khong tim thay GOOGLE_API_KEY trong .env")

client = genai.Client(api_key=api_key)

print("API Key da duoc doc.")
print("Dang kiem tra cac model Flash kha dung...")

for model in client.models.list():
    name = model.name or ""
    if "flash" in name.lower():
        print("-", name.removeprefix("models/"))

print("Hoan tat kiem tra.")
