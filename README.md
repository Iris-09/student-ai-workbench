# 🎓 Personal Student AI Workbench

Hệ thống trợ lý học tập và quản lý đồ án cá nhân chạy cục bộ (Windows / Python), kết hợp **Google ADK Multi-Agent**, **SQLite**, **Google Calendar OAuth2** và giao diện **Streamlit phong cách Notion** (hỗ trợ Dark/Light Mode, Font Mono/Sans).

## Tính năng chính
- **Student Agent:** Quản lý Workspace (đồ án/môn học), Kanban & bảng sửa task trực tiếp, tìm khoảng giờ trống và đồng bộ lịch 2 chiều với Google Calendar (có xác nhận Human-in-the-loop).
- **Subject Agent:** Đọc giáo trình/slide PDF cục bộ không giới hạn dung lượng, lưu ghi chú ôn tập (`confirmed_notes`) và theo dõi tiến độ từng chương.
- **Tiện ích mở rộng:** Tìm kiếm toàn cục (Global Search), Ghi chú nhanh có AI tự phân loại (Quick Capture), và Project Wiki đọc/sửa trực tiếp `PROJECT_CONTEXT.md`.

---

## Cài đặt nhanh trong 5 phút (Windows)

### Yêu cầu
- Python **3.11** hoặc **3.12**
- Một **Gemini API Key** miễn phí tạo tại [Google AI Studio](https://aistudio.google.com/apikey)

### Các bước cài đặt
1. **Clone dự án và tạo môi trường ảo:**
   ```bat
   git clone <LINK_REPO_CUA_BAN>
   cd student-ai-workbench
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Tạo file cấu hình `.env`:**
   ```bat
   copy .env.example .env
   ```
   Mở file `.env` và dán `GOOGLE_API_KEY` của bạn vào.

3. **Chạy ứng dụng:**
   Nhấp đúp **`run_dashboard.bat`** (hoặc chạy `streamlit run app.py`) rồi mở `http://localhost:8501`.

### (Tùy chọn) Kết nối Google Calendar
- Tạo OAuth 2.0 Client ID (loại *Desktop app*) trên Google Cloud Console và bật **Google Calendar API**.
- Tải file JSON về, đổi tên thành `credentials.json` và đặt tại `data\secrets\credentials.json`.
- Chạy 1 lần để cấp quyền:
  ```bat
  python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
  ```

> 📖 Xem hướng dẫn sử dụng chi tiết tại **`USER_GUIDE.md`** và hướng dẫn bảo trì tại **`MAINTENANCE.md`**.