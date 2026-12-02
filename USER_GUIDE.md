# Sổ Tay Vận Hành — Personal Student AI Workbench (M6.5)

Tài liệu hướng dẫn quy trình sử dụng hằng ngày, bảo trì và xử lý sự cố cho toàn bộ hệ thống gồm **Streamlit Dashboard (Notion-style)**, **Student Agent**, **Subject Agent**, **2 Coding Workspaces (Google Antigravity)** và **Google Calendar**.

---

## 1. Khởi động hệ thống hằng ngày

Tại thư mục gốc `C:\Users\Hoang\dev\student-ai-workbench`:

- **Giao diện chính (dùng hằng ngày):** Nhấp đúp `run_dashboard.bat` (hoặc chạy `streamlit run app.py --server.port 8501` trong `(.venv)`) → mở `http://localhost:8501`.
- **Giao diện Debug Google ADK (soi chi tiết log tool/event):** Nhấp đúp `run_adk.bat` → mở `http://127.0.0.1:8000`.

### Phân bổ Model mặc định (cấu hình tại `.env`)
- **Student Agent:** `gemini-3.5-flash-lite` (tốc độ cao, tiết kiệm quota cho quản lý workspace, task, tiến độ và lập lịch).
- **Subject Agent:** Chuỗi Auto-Fallback `gemini-4-hydrogen -> gemini-3.8-flash -> gemini-3.5-flash-lite` (tự động hạ cấp khi gặp lỗi `503` quá tải, `429` chạm giới hạn hoặc `404` chưa mở).

---

## 2. Quản lý Workspace & Công việc (Đồng bộ 2 chiều UI ↔ AI Chat)

Mọi thao tác trên Dashboard và qua Chatbot đều ghi trực tiếp vào `data\db\workbench.db`, nên bạn có thể chọn cách nào tiện hơn:

### Trang `🏠 Tổng quan`
- **Thêm Workspace mới:** Bấm **`➕ Thêm Workspace`** ở góc phải mục *Workspaces* (hoặc nhắn Student Agent: *"Tạo workspace môn học 'Mạch điện tử' mã CE124"*). Khi tạo loại **Môn học**, hệ thống tự sinh thư mục `sources/` và `confirmed_notes/`.
- **Lướt & Chỉnh sửa Workspace:** Khi có từ 4 workspace trở lên, dùng nút **`◀ ▶`** để lướt ngang. Bấm **`Mở chi tiết →`** dưới mỗi thẻ để đổi tên, kéo thanh tiến độ, sửa mã môn/học kỳ hoặc xóa workspace.
- **Tick hoàn thành tại chỗ:** Tại mục *Deadline trong 7 ngày tới* và *Công việc quá hạn*, bấm **`✔️ Xong`** để hoàn thành ngay — Chatbot sẽ cập nhật trạng thái tức thì.

### Trang `✅ Công việc & Handoff`
- **2 chế độ xem:** Chuyển linh hoạt giữa **🗂️ Kanban (4 cột)** và **📋 Bảng sửa trực tiếp** (nhấp đúp sửa tiêu đề, ưu tiên, trạng thái, hạn chót rồi bấm `💾 Lưu thay đổi bảng`).
- **Handoff Inbox:** Khi có file JSON báo cáo tiến độ từ Antigravity hoặc Subject Agent gửi sang `data\handoff\inbox\`, chỉ cần bấm **`Nhập vào SQLite`** để tự động cập nhật tiến độ và tạo các task tiếp theo.

---

## 3. Quy trình dùng AI Agents (`💬 Chat AI Agents`)

Lịch sử hội thoại của cả 2 Agent được lưu bền vững trong SQLite (`ui_chat_sessions`, `ui_chat_messages`). Bạn có thể chọn mở lại phiên chat cũ ở ô dropdown phía trên, bấm `➕ Phiên mới`, `🗑️ Xóa phiên`, hoặc bấm các nút gợi ý lệnh nhanh 1 chạm.

### Student Agent (Điều phối & Lập lịch)
- **Quản lý Workspace:** *"Tạo workspace đồ án 'IoT Smart Home'"*, *"Đổi tên workspace `course_main_subject` thành 'Kiến trúc máy tính'"*.
- **Tìm giờ trống & Xếp lịch:** *"Cho tôi xem khoảng giờ trống ngày mai"* (tự đối chiếu SQLite và Google Calendar, trả về nguyên các khoảng trống kèm tổng số giờ).
- **Tạo / Hủy lịch (Human-in-the-loop):** *"Đặt lịch 'Tối ưu FPS Smart Photobooth' cho `proj_smart_photobooth` từ 19:00 đến 21:00 ngày mai và đồng bộ Google Calendar."* → Agent luôn hỏi xác nhận trước khi tạo hoặc hủy.
- **Báo cáo tuần:** *"Tạo báo cáo tổng hợp tiến độ tuần này cho tôi."*

### Subject Agent (Học môn chuyên ngành)
1. Vào trang **`📚 Môn học (Subject)`**, chọn môn học và kéo thả file `.pdf`, `.md`, `.txt` vào khung **Tải tài liệu nguồn** (có thể bấm `🗑️` để xóa file cũ).
2. Sang **`💬 Chat AI Agents`** chọn **Subject Agent** để hỏi bài, giải thích công thức, tóm tắt chương hoặc tạo câu hỏi tự luyện bám sát slide.
3. Khi ưng ý bản tóm tắt, nhắn: *"Lưu bản tóm tắt này vào `confirmed_notes` giúp tôi"* và *"Ghi nhận tiến độ Chương 1 đã ôn tập"*.
4. Trước kỳ thi, mở lại trang **`📚 Môn học (Subject)`** để đọc kho ghi chú chuẩn toàn màn hình và xem lại bảng tiến độ từng chương (có nút `🗑️ Xóa chương` khi cần dọn).

---

## 4. Quy trình dùng 2 Coding Workspaces trên Google Antigravity

Hai thư mục dự án độc lập:
- `C:\Users\Hoang\dev\projects\smart-photobooth` (`proj_smart_photobooth`)
- `C:\Users\Hoang\dev\projects\embedded-systems-design` (`proj_embedded_design`)

1. **Mở riêng từng cửa sổ:** Làm đồ án nào chỉ mở đúng thư mục đó trong Antigravity (không mở thư mục cha `projects\`).
2. **Đầu phiên code:** Nhắn Coding Agent:
   > *"Đọc `@AGENT_RULES.md` và `@PROJECT_CONTEXT.md` trước, sau đó hỗ trợ tôi làm phần..."*
3. **Cuối phiên code (Handoff về Workbench):**
   - Nhắn Coding Agent:
     > *"Cập nhật `@PROJECT_CONTEXT.md` nếu có quyết định kỹ thuật mới, rồi xuất báo cáo handoff vào `handoff/latest_update.json` theo đúng schema trong `@AGENT_RULES.md`."*
   - Chạy 1 lệnh trong terminal dự án:
     ```bat
     python handoff\export_handoff.py
     ```
   - Mở Dashboard → **`✅ Công việc & Handoff`** → bấm **`Nhập vào SQLite`**.

---

## 5. Lịch học & Khắc phục hết hạn Token Google Calendar sau 7 ngày

Trên trang **`📅 Lịch học & Calendar`**, bạn có thể chọn xem nhanh **7 / 14 / 30 ngày tới** và gộp thời khóa biểu từ Google Calendar (các lịch trường/cá nhân sẽ hiển thị phân loại `Lịch trường / Cá nhân` và được Student Agent tự động né khi tìm giờ trống).

### Cách Publish OAuth App để Token tự gia hạn vĩnh viễn (không phải đăng nhập lại mỗi 7 ngày)
Mặc định ứng dụng Google Cloud ở trạng thái **Testing** sẽ làm hết hạn `token.json` sau 7 ngày. Để khắc phục hoàn toàn (vẫn **miễn phí 0 đồng**, không cần nộp hồ sơ xác minh vì chỉ có 1 mình bạn sử dụng):

1. Mở **Google Cloud Console**, chọn đúng project **`Student AI Workbench API`**.
2. Vào menu 3 gạch (góc trên bên trái) → **Google Auth Platform → Audience** *(hoặc **APIs & Services → OAuth consent screen**)*.
3. Tại mục **Publishing status** (đang là `Testing`), bấm **`PUBLISH APP`** → xác nhận chuyển sang **`In production`**.
4. Xóa file token cũ trên máy tính:
   ```bat
   del data\secrets\token.json
---

## 6. Bộ công cụ mở rộng phong cách Notion (M7)

- **🔍 Tìm kiếm toàn cục (Global Search):** Gõ từ khóa bất kỳ vào ô tìm kiếm ở đầu Sidebar rồi bấm **Tìm kiếm** để quét xuyên suốt *Công việc*, *Ghi chú nhanh*, *Ghi chú môn học (`confirmed_notes/`)* và *Lịch sử Handoff*.
- **📝 Ghi chú nhanh (Quick Capture):** Mở mục **Ghi chú nhanh** ở Sidebar để lưu nhanh ý tưởng hoặc việc vặt. Khi rảnh, bấm **`🤖 Nhờ Agent phân loại`** — hệ thống tự chuyển sang Student Agent để bóc tách các ghi chú thành task vào đúng workspace và dọn sạch hộp thư ghi chú.
- **📖 Project Wiki (Đồ án):** Tại trang **🏠 Tổng quan**, bấm **`Mở chi tiết →`** trên thẻ của một Đồ án → chuyển sang tab **`📖 Project Wiki & Handoff`** để xem *Blockers*, *Quyết định kỹ thuật* từ Handoff gần nhất và đọc/sửa trực tiếp file `PROJECT_CONTEXT.md` (đồng bộ thẳng với Google Antigravity).