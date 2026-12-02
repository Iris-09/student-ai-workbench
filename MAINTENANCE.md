# Sổ Tay Bảo Trì, Sao Lưu & An Toàn Git — Personal Student AI Workbench

Tài liệu kỹ thuật chứa sẵn các câu lệnh Command Prompt (Windows) để bảo trì, sao lưu dữ liệu, xử lý lỗi và đảm bảo an toàn bảo mật khi dùng lâu dài.

*(Luôn mở Command Prompt tại `C:\Users\Hoang\dev\student-ai-workbench` và bật môi trường ảo `.venv\Scripts\activate` trước khi chạy các lệnh Python bên dưới.)*

---

## 1. Sao lưu & Khôi phục dữ liệu (Backup & Restore)

Toàn bộ dữ liệu quan trọng nhất của bạn nằm ở **3 nơi** (đều bị `.gitignore` chặn đẩy lên GitHub nên bắt buộc tự sao lưu cục bộ hoặc lên Google Drive):
1. `data\db\workbench.db` — Toàn bộ workspace, công việc, lịch học, tiến độ và lịch sử chat AI.
2. `workspaces\` — Toàn bộ slide/giáo trình PDF và ghi chú đã xác nhận (`confirmed_notes/`).
3. `.env` và `data\secrets\` — API Key và chứng chỉ Google Calendar (`credentials.json`, `token.json`).

### Lệnh sao lưu nhanh ra thư mục riêng (ví dụ lưu sang `D:\Backups\workbench_backup`)
```bat
mkdir D:\Backups\workbench_backup 2>nul
copy /Y data\db\workbench.db D:\Backups\workbench_backup\
xcopy /E /I /Y workspaces D:\Backups\workbench_backup\workspaces
```

### Khôi phục dữ liệu khi cài lại máy hoặc chuyển máy mới
1. `git clone` repo về máy, `cd` vào thư mục dự án, tạo `.venv` và cài thư viện:
   ```bat
   cd C:\Users\Hoang\dev\student-ai-workbench
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Chép lại file `.env`, `data\secrets\credentials.json`, `data\db\workbench.db` và thư mục `workspaces\` vào đúng vị trí cũ.
3. Chạy `run_dashboard.bat` để hệ thống tự kiểm tra migration và mở lại bình thường.

---

## 2. Cấu hình Model & Xử lý lỗi API (`.env`)

Mở file `.env` tại thư mục gốc khi cần thay đổi:
- **Đổi API Key:** Sửa dòng `GOOGLE_API_KEY=...` (nếu tạo key mới trên Google AI Studio).
- **Đổi Model cho Student Agent:** Sửa dòng `STUDENT_AGENT_MODEL=gemini-3.5-flash-lite`.
- **Đổi chuỗi dự phòng cho Subject Agent:** Sửa dòng:
  ```env
  MODEL_FALLBACK_CHAIN=gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite
  ```
- **Lưu ý:** Sau mọi chỉnh sửa trong `.env`, bắt buộc tắt Dashboard (`Ctrl + C`) và chạy lại `run_dashboard.bat` để nạp cấu hình mới.

---

## 3. Bảo trì Google Calendar (OAuth2 Token)

Nếu tab Lịch hoặc Agent báo lỗi `invalid_grant`, `RefreshError` hoặc mất kết nối Google Calendar:
1. Xóa file token cũ:
   ```bat
   del data\secrets\token.json
   ```
2. Chạy lại lệnh cấp quyền:
   ```bat
   python -c "from src.services.calendar_service import _get_google_calendar_service; _get_google_calendar_service(); print('OK')"
   ```
3. Đăng nhập lại trên trình duyệt (nếu ứng dụng đã **Publish App** trên Google Cloud Console thì token sẽ tự gia hạn lâu dài, hiếm khi phải làm lại bước này).

---

## 4. Dọn dẹp cơ sở dữ liệu SQLite (Khi cần làm sạch)

### Kiểm tra và chạy lại toàn bộ Migrations (an toàn, không mất dữ liệu cũ)
```bat
python -c "from src.db.migrate import run_migrations; run_migrations(); print('Migrations OK')"
```

### Dọn sạch lịch sử Chat cũ trên Dashboard (nếu muốn giải phóng dung lượng DB)
```bat
python -c "from src.db.connection import db_session; c = db_session(); conn = c.__enter__(); conn.execute('DELETE FROM ui_chat_messages'); conn.execute('DELETE FROM ui_chat_sessions'); c.__exit__(None, None, None); print('Da xoa toan bo lich su chat UI!')"
```

### Chạy lại toàn bộ bộ kiểm thử tự động (sau khi sửa code)
```bat
for %f in (tests\test_*.py) do (echo === Running %~nf === & python -m tests.%~nf)
```

---

## 5. Bảo trì thư viện & Cảnh báo Streamlit

- **Cập nhật file `requirements.txt` sau khi cài thêm thư viện mới:**
  ```bat
  pip freeze | findstr /i "google-adk google-genai python-dotenv aiosqlite pydantic sqlalchemy greenlet pypdf google-api-python-client google-auth-oauthlib google-auth-httplib2 streamlit" > requirements.txt
  ```
- **Xử lý cảnh báo `use_container_width` của Streamlit:** Nếu muốn tắt hẳn dòng cảnh báo `Please replace 'use_container_width' with 'width'` trong terminal, mở `app.py` trong VS Code, bấm `Ctrl + H` (Find & Replace) và thay toàn bộ `use_container_width=True` thành `width="stretch"`, rồi lưu lại.

---

## 6. Checklist An Toàn Git (Bắt buộc kiểm tra trước mỗi lần `git push`)

Luôn chạy `git status` trước khi `git add .` và kiểm tra **tuyệt đối KHÔNG xuất hiện** các file/thư mục nhạy cảm sau:

| Không được xuất hiện trong `git status` | Lý do bảo mật |
| :--- | :--- |
| `.env` | Chứa `GOOGLE_API_KEY` cá nhân |
| `data/secrets/`, `credentials.json`, `token.json` | Chứa khóa OAuth2 truy cập Google Calendar |
| `data/db/*.db` (`workbench.db`, `adk_sessions.db`) | Chứa dữ liệu học tập, lịch và hội thoại cá nhân |
| `.venv/` | Môi trường Python nặng hàng trăm MB |
| `workspaces/*/sources/*.pdf`, `data/handoff/inbox/*.json` | Tài liệu học tập và báo cáo tiến độ riêng tư |

### Xử lý khẩn cấp nếu lỡ `git add` nhầm file nhạy cảm (trước khi `git commit`)
```bat
git reset HEAD .env
git reset HEAD data/secrets/
```
*(Nếu lỡ đã `git push` file `.env` hoặc `credentials.json` lên GitHub công khai, hãy **thu hồi/xóa ngay API Key** trên Google AI Studio và tạo lại OAuth Client mới trên Google Cloud Console thay vì chỉ xóa commit.)*