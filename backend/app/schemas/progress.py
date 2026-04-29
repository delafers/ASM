import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── Stage completion payload ──────────────────────────────────────────────────

class StageCompletionData(BaseModel):
    """Данные, передаваемые при закрытии одного этапа."""
    completed: bool
    data: dict[str, Any] = Field(default_factory=dict, description="Значения кастомных полей этапа")


# ── Progress entry ────────────────────────────────────────────────────────────

class ProgressCreate(BaseModel):
    """Создаёт запись прогресса (subject × process). Все этапы ставятся в false."""
    subject_id: uuid.UUID
    process_id: uuid.UUID


class StageProgressUpdate(BaseModel):
    """Обновление одного этапа внутри записи прогресса."""
    completed: bool
    data: dict[str, Any] = Field(default_factory=dict)


# ── Read schemas ──────────────────────────────────────────────────────────────

class StageSnapshot(BaseModel):
    """Состояние одного этапа в записи прогресса."""
    stage_id: uuid.UUID
    stage_name: str
    stage_order: int
    completed: bool
    completed_at: datetime | None
    completed_by: uuid.UUID | None
    auto_filled: bool
    data: dict[str, Any]


class ProgressRead(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID
    process_id: uuid.UUID
    process_version: int
    stage_data: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProgressReadDetailed(BaseModel):
    """Расширенный вид: этапы раскрыты в порядке order_index."""
    id: uuid.UUID
    subject_id: uuid.UUID
    process_id: uuid.UUID
    process_name: str
    process_version: int
    stages: list[StageSnapshot]
    total_stages: int
    completed_stages: int
    completion_percent: float
    created_at: datetime
    updated_at: datetime


class ProcessVersionRead(BaseModel):
    id: uuid.UUID
    process_id: uuid.UUID
    version_number: int
    stage_order: list[str]
    change_description: str | None
    changed_by: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
