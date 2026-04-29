import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    subject_type: str = Field(min_length=1, max_length=100)
    external_id: str | None = Field(default=None, max_length=255)
    metadata_: dict[str, Any] | None = Field(default=None, alias="metadata")

    model_config = {"populate_by_name": True}


class SubjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    external_id: str | None = None
    metadata_: dict[str, Any] | None = Field(default=None, alias="metadata")
    is_active: bool | None = None

    model_config = {"populate_by_name": True}


class SubjectRead(BaseModel):
    id: uuid.UUID
    name: str
    subject_type: str
    external_id: str | None
    metadata_: dict[str, Any] | None = Field(alias="metadata_")
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True, "populate_by_name": True}
