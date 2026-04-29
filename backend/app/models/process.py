import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class Process(BaseModel):
    """
    Шаблон бизнес-процесса, который проходят субъекты (сотрудники, заявки, оборудование…).
    Субъекты одного процесса имеют одинаковый subject_type.
    """

    __tablename__ = "processes"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Тип субъекта, которому применяется процесс (произвольная строка, задаётся администратором)
    subject_type: Mapped[str] = mapped_column(String(100), nullable=False)

    # Текущий номер версии схемы этапов; растёт при каждом изменении состава этапов
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )

    # Relationships
    created_by_user: Mapped["User"] = relationship(  # noqa: F821
        "User", back_populates="processes_created", foreign_keys=[created_by]
    )
    stages: Mapped[list["Stage"]] = relationship(  # noqa: F821
        "Stage", back_populates="process", order_by="Stage.order_index", cascade="all, delete-orphan"
    )
    versions: Mapped[list["ProcessVersion"]] = relationship(  # noqa: F821
        "ProcessVersion", back_populates="process", order_by="ProcessVersion.version_number", cascade="all, delete-orphan"
    )
    progress_entries: Mapped[list["ProgressEntry"]] = relationship(  # noqa: F821
        "ProgressEntry", back_populates="process", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Process '{self.name}' v{self.current_version}>"
