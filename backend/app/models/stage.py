import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class Stage(BaseModel):
    """
    Этап процесса. Порядок этапов задаётся полем order_index.

    field_schema — JSONB-массив описаний кастомных полей, которые должен
    заполнить исполнитель при закрытии этапа:
    [
      {"name": "grade",   "type": "number",  "label": "Оценка",      "required": true},
      {"name": "comment", "type": "text",    "label": "Комментарий", "required": false},
      {"name": "result",  "type": "select",  "label": "Результат",   "required": true,
       "options": ["Пройдено", "Зачтено", "Отказ"]}
    ]
    Поддерживаемые типы: text | number | boolean | date | url | select
    """

    __tablename__ = "stages"

    process_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Позиция в процессе (0-based). При вставке промежуточного этапа индексы остальных сдвигаются.
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)

    # Схема кастомных полей для этого этапа
    field_schema: Mapped[list | None] = mapped_column(JSONB, nullable=True, default=list)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    process: Mapped["Process"] = relationship("Process", back_populates="stages")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Stage '{self.name}' [{self.order_index}] process={self.process_id}>"
