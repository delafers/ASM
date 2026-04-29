from sqlalchemy import Boolean, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class Subject(BaseModel):
    """
    Субъект, который проходит бизнес-процессы: сотрудник, оборудование, заявка и т.д.
    Тип субъекта — произвольная строка, должна совпадать с Process.subject_type.

    external_id — идентификатор из внешней CRM для последующей интеграции.
    metadata — произвольный JSONB с доп. атрибутами (табельный номер, адрес, серийный номер и т.п.).
    """

    __tablename__ = "subjects"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    subject_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True, default=dict)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    progress_entries: Mapped[list["ProgressEntry"]] = relationship(  # noqa: F821
        "ProgressEntry", back_populates="subject", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Subject '{self.name}' [{self.subject_type}]>"
