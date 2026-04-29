import uuid

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class ProcessVersion(BaseModel):
    """
    Снимок схемы этапов процесса на каждое изменение (добавление / удаление / переупорядочивание).

    stage_order — упорядоченный список UUID этапов в момент создания версии.
    Позволяет понять, какая цепочка этапов существовала у старых записей прогресса.
    """

    __tablename__ = "process_versions"

    process_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)

    # Упорядоченный список UUID этапов, актуальных на эту версию
    stage_order: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    change_description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    changed_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    # Relationships
    process: Mapped["Process"] = relationship("Process", back_populates="versions")  # noqa: F821
    changed_by_user: Mapped["User"] = relationship("User", back_populates="process_versions_authored")  # noqa: F821

    def __repr__(self) -> str:
        return f"<ProcessVersion process={self.process_id} v{self.version_number}>"
