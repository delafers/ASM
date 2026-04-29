import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.deps import CurrentUser, DbDep, ManagerOrAdmin
from app.models.process import Process
from app.models.process_version import ProcessVersion
from app.models.progress import ProgressEntry
from app.models.stage import Stage
from app.models.subject import Subject
from app.schemas.progress import (
    ProgressCreate,
    ProgressRead,
    ProgressReadDetailed,
    ProcessVersionRead,
    StageProgressUpdate,
)
from app.services.progress_service import (
    get_progress_detailed,
    init_progress_entry,
    update_stage_progress,
)

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.post("/", response_model=ProgressRead, status_code=status.HTTP_201_CREATED)
async def create_progress_entry(body: ProgressCreate, db: DbDep, _: ManagerOrAdmin):
    # Проверяем существование субъекта и процесса
    subject_r = await db.execute(select(Subject).where(Subject.id == body.subject_id, Subject.is_active.is_(True)))
    if not subject_r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Субъект не найден или неактивен")

    process_r = await db.execute(select(Process).where(Process.id == body.process_id, Process.is_active.is_(True)))
    if not process_r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Процесс не найден или неактивен")

    # Дубликат?
    dup = await db.execute(
        select(ProgressEntry).where(
            ProgressEntry.subject_id == body.subject_id,
            ProgressEntry.process_id == body.process_id,
        )
    )
    if dup.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Запись прогресса уже существует")

    entry = await init_progress_entry(db, body.subject_id, body.process_id)
    await db.flush()
    await db.refresh(entry)
    return entry


@router.get("/", response_model=list[ProgressRead])
async def list_progress_entries(
    db: DbDep,
    _: CurrentUser,
    subject_id: uuid.UUID | None = Query(None),
    process_id: uuid.UUID | None = Query(None),
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
):
    q = select(ProgressEntry)
    if subject_id:
        q = q.where(ProgressEntry.subject_id == subject_id)
    if process_id:
        q = q.where(ProgressEntry.process_id == process_id)
    q = q.order_by(ProgressEntry.updated_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{entry_id}", response_model=ProgressReadDetailed)
async def get_progress_detail(entry_id: uuid.UUID, db: DbDep, _: CurrentUser):
    result = await db.execute(select(ProgressEntry).where(ProgressEntry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Запись прогресса не найдена")
    return await get_progress_detailed(db, entry)


@router.get("/subject/{subject_id}/process/{process_id}", response_model=ProgressReadDetailed)
async def get_subject_process_progress(
    subject_id: uuid.UUID,
    process_id: uuid.UUID,
    db: DbDep,
    _: CurrentUser,
):
    result = await db.execute(
        select(ProgressEntry).where(
            ProgressEntry.subject_id == subject_id,
            ProgressEntry.process_id == process_id,
        )
    )
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Запись прогресса не найдена")
    return await get_progress_detailed(db, entry)


@router.patch("/{entry_id}/stage/{stage_id}", response_model=ProgressRead)
async def update_stage(
    entry_id: uuid.UUID,
    stage_id: uuid.UUID,
    body: StageProgressUpdate,
    db: DbDep,
    actor: ManagerOrAdmin,
):
    result = await db.execute(select(ProgressEntry).where(ProgressEntry.id == entry_id))
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Запись прогресса не найдена")

    stage_r = await db.execute(
        select(Stage).where(Stage.id == stage_id, Stage.process_id == entry.process_id)
    )
    if not stage_r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Этап не найден в этом процессе")

    entry = await update_stage_progress(db, entry, stage_id, body.completed, body.data, actor)
    await db.flush()
    await db.refresh(entry)
    return entry


# ── Version history ────────────────────────────────────────────────────────────

@router.get("/versions/{process_id}", response_model=list[ProcessVersionRead])
async def get_process_versions(process_id: uuid.UUID, db: DbDep, _: CurrentUser):
    result = await db.execute(
        select(ProcessVersion)
        .where(ProcessVersion.process_id == process_id)
        .order_by(ProcessVersion.version_number.desc())
    )
    return result.scalars().all()
