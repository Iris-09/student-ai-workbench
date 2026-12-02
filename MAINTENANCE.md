# Sổ Tay Bảo Trì, Sao Lưu & An Toàn Git — Personal Student AI Workbench

Tài liệu kỹ thuật chứa sẵn các câu lệnh Command Prompt (Windows) để bảo trì, sao lưu dữ liệu, xử lý lỗi và đảm bảo an toàn bảo mật khi dùng lâu dài.

*(Luôn mở Command Prompt tại `C:\Users\Hoang\dev\student-ai-workbench` và bật môi trường ảo `.venv\Scripts\activate` trước khi chạy các lệnh Python bên dưới.)*

---

## 1. Sao lưu & Khôi phục dữ liệu (Backup & Restore)

Toàn bộ dữ liệu quan trọng nhất của bạn nằm ở **3 nơi** (đều bị `.gitignore` chặn đẩy lên GitHub nên bắt buộc tự sao lưu cục bộ hoặc lên Google Drive):
1. `data\db\workbench.db` — Toàn bộ workspace, công việc, lịch học, tiến độ và lịch sử chat AI.
2. `workspaces\` — Toàn bộ slide/giáo trình PDF và ghi chú đã xác nhận (`confirmed_notes/`).
3. `.env` và `data\secrets\` — API Key và chứng chỉ Google Calendar (`credentials.json`, `token.json`).

### Lệnh sao lưu nhanh ra thư mục riêng (ví dụ lưu sang `D:\Backups\workbench` hoặc thư mục Google Drive)
```bat
mkdir D:\Backups\workbench_backup 2>nul
copy /Y data\db\workbench.db D:\Backups\workbench_backup\
xcopy /E /I /Y workspaces D:\Backups\workbench_backup\workspaces