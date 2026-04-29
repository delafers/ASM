"""Initial schema — users, processes, stages, subjects, progress_entries, process_versions

Revision ID: 001
Revises:
Create Date: 2026-04-01
"""

from typing import Sequence, Union
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── users ─────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("admin", "manager", "viewer", name="user_role"),
            nullable=False,
            server_default="viewer",
        ),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("subject_id", UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # ── processes ─────────────────────────────────────────────────────────────
    op.create_table(
        "processes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("subject_type", sa.String(100), nullable=False),
        sa.Column("current_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── stages ────────────────────────────────────────────────────────────────
    op.create_table(
        "stages",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("process_id", UUID(as_uuid=True), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("order_index", sa.Integer, nullable=False),
        sa.Column("field_schema", JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_stages_process_id", "stages", ["process_id"])

    # ── subjects ──────────────────────────────────────────────────────────────
    op.create_table(
        "subjects",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("subject_type", sa.String(100), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=True),
        sa.Column("metadata", JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_subjects_subject_type", "subjects", ["subject_type"])
    op.create_index("ix_subjects_external_id", "subjects", ["external_id"])

    # ── progress_entries ──────────────────────────────────────────────────────
    op.create_table(
        "progress_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("subject_id", UUID(as_uuid=True), sa.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("process_id", UUID(as_uuid=True), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("process_version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("stage_data", JSONB, nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("subject_id", "process_id", name="uq_progress_subject_process"),
    )
    op.create_index("ix_progress_subject_id", "progress_entries", ["subject_id"])
    op.create_index("ix_progress_process_id", "progress_entries", ["process_id"])

    # GIN-индекс для быстрого поиска по JSONB (опционально, но полезно при миллионах записей)
    op.execute("CREATE INDEX ix_progress_stage_data_gin ON progress_entries USING gin (stage_data)")

    # ── process_versions ──────────────────────────────────────────────────────
    op.create_table(
        "process_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("process_id", UUID(as_uuid=True), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=False),
        sa.Column("stage_order", JSONB, nullable=False, server_default="[]"),
        sa.Column("change_description", sa.String(500), nullable=True),
        sa.Column("changed_by", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_process_versions_process_id", "process_versions", ["process_id"])

    # updated_at trigger (PostgreSQL)
    op.execute("""
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ language 'plpgsql';
    """)

    for table in ("users", "processes", "stages", "subjects", "progress_entries", "process_versions"):
        op.execute(f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
        """)


def downgrade() -> None:
    for table in ("users", "processes", "stages", "subjects", "progress_entries", "process_versions"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table}")

    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column()")
    op.execute("DROP INDEX IF EXISTS ix_progress_stage_data_gin")

    op.drop_table("process_versions")
    op.drop_table("progress_entries")
    op.drop_table("subjects")
    op.drop_table("stages")
    op.drop_table("processes")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS user_role")
