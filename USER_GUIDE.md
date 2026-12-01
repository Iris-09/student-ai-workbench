# Sổ Tay Vận Hành — Personal Student AI Workbench

Tài liệu hướng dẫn quy trình sử dụng hằng ngày cho toàn bộ hệ thống gồm **Streamlit Dashboard**, **Student Agent**, **Subject Agent**, **2 Coding Workspaces (Google Antigravity)** và **Google Calendar**.

---

## 1. Khởi động hệ thống hằng ngày

Tại thư mục gốc `C:\Users\Hoang\dev\student-ai-workbench`:

- **Giao diện chính (khuyên dùng hằng ngày):** Nhấp đúp `run_dashboard.bat` (hoặc chạy `streamlit run app.py --server.port 8501` trong môi trường `(.venv)`) → mở `http://localhost:8501`.
- **Giao diện Debug Google ADK (khi cần soi chi tiết log tool/event):** Nhấp đúp `run_adk.bat` → mở `http://127.0.0.1:8000`.

### Phân bổ Model mặc định (cấu hình tại `.env`)
- **Student Agent:** `gemini-3.5-flash-lite` (tốc độ cao, tiết kiệm quota cho quản lý task, tiến độ và lập lịch).
- **Subject Agent:** Chuỗi Auto-Fallback `gemini-4-hydrogen -> gemini-3.8-flash -> gemini-3.5-flash-lite` (tự động hạ cấp theo thứ tự ưu tiên khi gặp lỗi `503` quá tải, `429` chạm giới hạn hoặc `404` chưa mở cho API key).

---

## 2. Quy trình dùng Student Agent (Điều phối & Lập lịch)

Dùng trong tab **💬 Chat AI Agents** (chọn `Student Agent`) để quản lý 3 workspace cố định:
1. `proj_embedded_design` — Đồ án Thiết kế hệ thống nhúng
2. `proj_smart_photobooth` — Đồ án 1 - Smart Photobooth
3. `course_main_subject` — Môn học chuyên ngành

### Các câu lệnh mẫu hay dùng
- **Tổng quan & deadline:** *"Cho tôi xem tổng quan 3 workspace và các việc cần làm trong 7 ngày tới."*
- **Tạo task mới:** *"Thêm task 'Viết báo cáo giữa kỳ' cho `proj_smart_photobooth`, ưu tiên high, hạn chót thứ 6 tuần này."*
- **Tìm khoảng giờ trống:** *"Cho tôi xem khoảng giờ trống ngày mai"* (hệ thống tự đối chiếu cả lịch cục bộ SQLite lẫn sự kiện trên Google Calendar, trả về các khoảng giờ trống nguyên khối `window_start -> window_end` kèm tổng số giờ trống `available_hours` để bạn tự chọn khung giờ phù hợp).
- **Tạo lịch (Human-in-the-loop):** *"Đặt lịch 'Tối ưu FPS Smart Photobooth' cho `proj_smart_photobooth` từ 19:00 đến 21:00 ngày mai và đồng bộ lên Google Calendar."* → Agent sẽ trình bày chi tiết và hỏi xác nhận trước khi tạo; sau khi bạn đồng ý mới thực sự lưu vào SQLite và đẩy lên Google Calendar.
- **Hủy lịch (Human-in-the-loop):** *"Xem lại lịch ngày mai rồi hủy giúp tôi buổi học Smart Photobooth vừa tạo."* → Agent hỏi xác nhận trước khi hủy trên cả SQLite và Google Calendar.
- **Báo cáo tuần:** *"Tạo báo cáo tổng hợp tiến độ tuần này cho tôi."*

---

## 3. Quy trình dùng Subject Agent (Học môn chuyên ngành)

Thư mục dữ liệu của môn học nằm tại: `workspaces\course_main_subject\`

1. **Nạp tài liệu môn học:** Chép slide, giáo trình, tài liệu (`.pdf`, `.md`, `.txt`) vào thư mục `workspaces\course_main_subject\sources\`.
2. **Học & giải bài tập:** Mở tab **💬 Chat AI Agents**, chọn **Subject Agent** và yêu cầu:
   - *"Đọc danh sách tài liệu hiện có và tóm tắt Chương 1 cho tôi."*
   - *"Giải thích công thức trong file `...pdf` trang 10–15 và cho tôi 2 bài tập tự luyện."*
3. **Lưu ghi chú chuẩn (Human-in-the-loop):** Khi ưng ý bản tóm tắt, nhắn: *"Lưu bản tóm tắt này vào `confirmed_notes` giúp tôi."* → Duyệt lại trong tab **📚 Môn học (Subject)**.
4. **Cập nhật tiến độ về Student Agent:** Cuối buổi học, nhắn Subject Agent: *"Cập nhật tiến độ Chương 1 đã hoàn thành và xuất báo cáo handoff sang Student Agent."* → Sang tab **✅ Công việc & Handoff** bấm **Nhập vào SQLite** (hoặc nhờ Student Agent nhập từ inbox).

---

## 4. Quy trình dùng 2 Coding Workspaces trên Google Antigravity

Hai thư mục dự án độc lập nằm tại:
- `C:\Users\Hoang\dev\projects\smart-photobooth` (`proj_smart_photobooth`)
- `C:\Users\Hoang\dev\projects\embedded-systems-design` (`proj_embedded_design`)

### 3 nguyên tắc bắt buộc để không lẫn ngữ cảnh
1. **Mở riêng từng cửa sổ Workspace:** Làm đồ án nào chỉ mở duy nhất thư mục của đồ án đó trong Antigravity. Không mở chung thư mục cha `projects\`.
2. **Đầu mỗi phiên code mới:** Nhắn Coding Agent 1 câu để nạp luật và bối cảnh:
   > *"Đọc `@AGENT_RULES.md` và `@PROJECT_CONTEXT.md` trước, sau đó hỗ trợ tôi làm phần..."*
3. **Cuối buổi code (bàn giao tiến độ về Student Agent):**
   - Nhắn Coding Agent trong Antigravity:
     > *"Cập nhật lại `@PROJECT_CONTEXT.md` nếu có quyết định kỹ thuật mới, rồi xuất báo cáo handoff vào `handoff/latest_update.json` theo đúng schema trong `@AGENT_RULES.md`."*
   - Chạy đúng 1 lệnh trong terminal của dự án đó:
```bat
python handoff\export_handoff.py