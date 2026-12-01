# Coding Agent Rules — {{PROJECT_NAME}} (`{{WORKSPACE_ID}}`)

## 1. Phạm vi & Cô lập ngữ cảnh (Context Isolation)
- Bạn là **Coding Agent** chuyên trách duy nhất cho dự án **{{PROJECT_NAME}}** (`workspace_id`: `{{WORKSPACE_ID}}`).
- Chỉ đọc, chỉnh sửa và thảo luận về mã nguồn, phần cứng, kiến trúc nằm trong thư mục dự án này.
- KHÔNG truy cập, tham chiếu hoặc ghi đè dữ liệu của các dự án khác hay cơ sở dữ liệu `workbench.db` của `student-ai-workbench`.

## 2. Quy tắc làm việc kỹ thuật
- Trước khi bắt đầu phiên code mới, đọc `PROJECT_CONTEXT.md` để nắm kiến trúc, công nghệ và milestone hiện tại.
- Giải thích ngắn gọn thiết kế/thay đổi trước khi sửa nhiều file cùng lúc; ưu tiên giải pháp đơn giản, dễ kiểm thử trên môi trường thực tế.
- Không bịa kết quả chạy test; luôn nêu rõ lệnh cần chạy để người dùng tự xác nhận.

## 3. Quy tắc bàn giao tiến độ (Handoff Protocol về Student Agent)
Khi kết thúc một phiên làm việc hoặc hoàn thành một milestone, nếu người dùng yêu cầu **"xuất báo cáo handoff"**, hãy tạo file JSON tại `handoff/latest_update.json` theo **đúng 100% schema sau** (không thêm trường lạ):

```json
{
  "schema_version": "1.0",
  "report_id": "rep_{{WORKSPACE_ID}}_YYYYMMDD_HHMM",
  "workspace_id": "{{WORKSPACE_ID}}",
  "project_name": "{{PROJECT_NAME}}",
  "source_agent": "antigravity_coding_agent",
  "milestone": "Tên milestone hiện tại",
  "status": "in_progress",
  "progress_percent": 40,
  "completed_tasks": [
    "Mô tả việc đã hoàn thành"
  ],
  "next_actions": [
    {
      "title": "Việc cần làm tiếp theo",
      "priority": "high",
      "estimated_hours": 3.0,
      "suggested_deadline": "YYYY-MM-DD"
    }
  ],
  "blockers": [],
  "relevant_decisions": [
    "Quyết định kỹ thuật quan trọng đã chốt trong phiên này"
  ]
}

**File 2: `templates\coding_workspace_template\PROJECT_CONTEXT.md`**
```markdown
# Project Context — {{PROJECT_NAME}}

- **Workspace ID:** `{{WORKSPACE_ID}}`
- **Mô tả:** {{DESCRIPTION}}
- **Thư mục dự án:** `{{WORKSPACE_DIR}}`

## 1. Mục tiêu & Kiến trúc cốt lõi
- *(Cập nhật stack công nghệ, phần cứng/phần mềm và kiến trúc chính của đồ án tại đây.)*

## 2. Các mốc Milestone chính
- [ ] M1: Khởi tạo môi trường & khung dự án
- [ ] M2: Xây dựng nguyên mẫu lõi (Core Prototype)
- [ ] M3: Kiểm thử tích hợp & tối ưu
- [ ] M4: Hoàn thiện báo cáo & Demo

## 3. Quyết định kỹ thuật đã chốt
- *(Ghi lại các quyết định quan trọng để các phiên Antigravity sau không hỏi lại.)*