import uuid

from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class ProgressEntry(BaseModel):
    """
    Прогресс субъекта по конкретному процессу. Одна строка на пару (subject, process).

    stage_data — JSONB-словарь, ключи — UUID этапов:
    {
      "3f7a…": {
        "completed":      true,
        "completed_at":   "2025-01-15T10:00:00Z",
        "completed_by":   "user-uuid",
        "auto_filled":    false,        // true — заполнено автоматически при вставке нового этапа
        "data": {                       // значения кастомных полей этапа
          "grade": 87,
          "comment": "Отлично"
        }
      },
      "9b2c…": {
        "completed": false,
        "completed_at": null,
        "completed_by": null,
        "auto_filled": false,
        "data": {}
      }
    }

    process_version — версия процесса, с которой синхронизирована эта запись.
    При добавлении/удалении этапа сервис обновляет stage_data и bumps process_version.
    """

    __tablename__ = "progress_entries"

    __table_args__ = (
        UniqueConstraint("subject_id", "process_id", name="uq_progress_subject_process"),
    )

    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    process_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Версия процесса на момент последней синхронизации
    process_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    stage_data: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Relationships
    subject: Mapped["Subject"] = relationship("Subject", back_populates="progress_entries")  # noqa: F821
    process: Mapped["Process"] = relationship("Process", back_populates="progress_entries")  # noqa: F821

    def __repr__(self) -> str:
        return f"<ProgressEntry subject={self.subject_id} process={self.process_id} v{self.process_version}>"
