import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


# ── Field schema definitions (what admin sets per stage) ──────────────────────

FieldType = Literal["text", "number", "boolean", "date", "url", "select"]


class StageFieldDefinition(BaseModel):
    name: str = Field(min_length=1, max_length=100, description="Программное имя поля (snake_case)")
    type: FieldType
    label: str = Field(min_length=1, max_length=255, description="Читаемое название поля")
    required: bool = False
    options: list[str] | None = Field(
        default=None, description="Только для type=select — список допустимых значений"
    )

    @model_validator(mode="after")
    def options_required_for_select(self) -> "StageFieldDefinition":
        if self.type == "select" and not self.options:
            raise ValueError("options обязателен для type=select")
        if self.type != "select" and self.options is not None:
            self.options = None
        return self


# ── Stage CRUD ────────────────────────────────────────────────────────────────

class StageCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    order_index: int = Field(ge=0, description="Позиция в процессе (0-based). Существующие этапы сдвинутся.")
    field_schema: list[StageFieldDefinition] = Field(default_factory=list)


class StageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    field_schema: list[StageFieldDefinition] | None = None
    is_active: bool | None = None


class StageReorder(BaseModel):
    """Изменение позиции этапа внутри процесса."""
    new_order_index: int = Field(ge=0)
    change_description: str | None = None


class StageRead(BaseModel):
    id: uuid.UUID
    process_id: uuid.UUID
    name: str
    description: str | None
    order_index: int
    field_schema: list[Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
