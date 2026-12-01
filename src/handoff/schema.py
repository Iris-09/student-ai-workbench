from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.config import now_iso
from src.services.task_service import VALID_PRIORITIES, normalize_deadline

VALID_MILESTONE_STATUSES = ("pending", "in_progress", "completed", "blocked")


class NextActionItem(BaseModel):
    """Mot cong viec tiep theo (next action) se duoc chuyen thanh task trong SQLite."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, description="Tiêu đề công việc tiếp theo")
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    estimated_hours: Optional[float] = Field(default=None, gt=0)
    suggested_deadline: Optional[str] = None
    description: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Tiêu đề của next_action không được để trống.")
        return cleaned

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, value: str) -> str:
        cleaned = str(value or "medium").strip().lower()
        if cleaned not in VALID_PRIORITIES:
            raise ValueError(
                f"Mức ưu tiên '{value}' không hợp lệ. Chỉ chấp nhận: {', '.join(VALID_PRIORITIES)}."
            )
        return cleaned

    @field_validator("suggested_deadline")
    @classmethod
    def validate_deadline(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return normalize_deadline(value)


class ProjectUpdateReport(BaseModel):
    """Schema chuan cho bao cao ban giao tien do (Handoff JSON) gui ve Student Agent."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default="1.0", min_length=1)
    report_id: str = Field(..., min_length=1, description="Mã duy nhất của báo cáo để chống nhập trùng")
    workspace_id: str = Field(..., min_length=1, description="Mã workspace đích trong Project Registry")
    project_name: Optional[str] = None
    source_agent: str = Field(
        default="antigravity_coding_agent",
        min_length=1,
        description="Tên nguồn tạo báo cáo (vd: antigravity_coding_agent, subject_agent, manual)",
    )
    updated_at: str = Field(default_factory=now_iso)
    milestone: str = Field(..., min_length=1, description="Tên milestone hoặc chương đang báo cáo")
    status: Literal["pending", "in_progress", "completed", "blocked"] = "in_progress"
    progress_percent: Optional[int] = Field(default=None, ge=0, le=100)
    completed_tasks: list[str] = Field(default_factory=list)
    next_actions: list[NextActionItem] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    estimated_hours: Optional[float] = Field(default=None, gt=0)
    suggested_deadlines: list[str] = Field(default_factory=list)
    relevant_decisions: list[str] = Field(default_factory=list)

    @field_validator("report_id", "workspace_id", "milestone", "source_agent")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Trường văn bản bắt buộc không được để trống.")
        return cleaned

    @field_validator("updated_at")
    @classmethod
    def validate_updated_at(cls, value: str) -> str:
        normalized = normalize_deadline(value)
        if not normalized:
            raise ValueError("updated_at không được để trống.")
        return normalized

    @field_validator("next_actions", mode="before")
    @classmethod
    def coerce_next_actions(cls, value):
        """Cho phep nhap next_actions bang chuoi don gian hoac dict chi tiet."""
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError("next_actions phải là một danh sách (list).")

        normalized_items = []
        for item in value:
            if isinstance(item, str):
                normalized_items.append({"title": item})
            elif isinstance(item, (dict, NextActionItem)):
                normalized_items.append(item)
            else:
                raise ValueError("Mỗi phần tử trong next_actions phải là chuỗi hoặc object hợp lệ.")
        return normalized_items

    @field_validator("completed_tasks", "blockers", "relevant_decisions")
    @classmethod
    def clean_string_lists(cls, items: list[str]) -> list[str]:
        return [item.strip() for item in items if isinstance(item, str) and item.strip()]

    @field_validator("suggested_deadlines")
    @classmethod
    def validate_suggested_deadlines(cls, items: list[str]) -> list[str]:
        return [normalize_deadline(d) for d in items if d and d.strip()]