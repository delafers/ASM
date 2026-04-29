import enum
import uuid

from sqlalchemy import Boolean, Enum, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import BaseModel


class UserRole(str, enum.Enum):
    admin = "admin"
    manager = "manager"
    viewer = "viewer"


class User(BaseModel):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), nullable=False, default=UserRole.viewer
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # When this system user is also a subject (e.g. an employee going through a process)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )

    processes_created: Mapped[list["Process"]] = relationship(  # noqa: F821
        "Process", back_populates="created_by_user", foreign_keys="Process.created_by"
    )
    process_versions_authored: Mapped[list["ProcessVersion"]] = relationship(  # noqa: F821
        "ProcessVersion", back_populates="changed_by_user"
    )

    def __repr__(self) -> str:
        return f"<User {self.email} [{self.role}]>"
