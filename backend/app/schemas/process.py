from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from app.schemas.stage import StageRead


class ProcessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    subject_type: str = Field(min_length=1, max_length=100)


class ProcessUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    is_active: bool | None = None


class ProcessRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    subject_type: str
    current_version: int
    is_active: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProcessReadWithStages(ProcessRead):
    stages: list[StageRead] = []

    model_config = {"from_attributes": True}


# Resolve forward references at module load time
from app.schemas.stage import StageRead  # noqa: E402, F811, PLC0415

ProcessReadWithStages.model_rebuild()
