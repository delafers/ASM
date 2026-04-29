import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.deps import AdminRequired, CurrentUser, DbDep, ManagerOrAdmin
from app.models.process import Process
from app.schemas.process import ProcessCreate, ProcessRead, ProcessReadWithStages, ProcessUpdate

router = APIRouter(prefix="/processes", tags=["Processes"])


@router.post("/", response_model=ProcessRead, status_code=status.HTTP_201_CREATED)
async def create_process(body: ProcessCreate, db: DbDep, actor: AdminRequired):
    process = Process(
        name=body.name,
        description=body.description,
        subject_type=body.subject_type,
        created_by=actor.id,
        current_version=1,
    )
    db.add(process)
    await db.flush()
    await db.refresh(process)
    return process


@router.get("/", response_model=list[ProcessRead])
async def list_processes(
    db: DbDep,
    _: CurrentUser,
    active_only: bool = Query(True),
    subject_type: str | None = Query(None),
):
    q = select(Process)
    if active_only:
        q = q.where(Process.is_active.is_(True))
    if subject_type:
        q = q.where(Process.subject_type == subject_type)
    result = await db.execute(q.order_by(Process.created_at.desc()))
    return result.scalars().all()


@router.get("/{process_id}", response_model=ProcessReadWithStages)
async def get_process(process_id: uuid.UUID, db: DbDep, _: CurrentUser):
    result = await db.execute(
        select(Process)
        .where(Process.id == process_id)
        .options(selectinload(Process.stages))
    )
    process = result.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Процесс не найден")
    return process


@router.patch("/{process_id}", response_model=ProcessRead)
async def update_process(
    process_id: uuid.UUID,
    body: ProcessUpdate,
    db: DbDep,
    _: AdminRequired,
):
    result = await db.execute(select(Process).where(Process.id == process_id))
    process = result.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Процесс не найден")

    for field, value in body.model_dump(exclude_none=True).items():
        setattr(process, field, value)
    await db.flush()
    await db.refresh(process)
    return process


@router.delete("/{process_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_process(process_id: uuid.UUID, db: DbDep, _: AdminRequired):
    result = await db.execute(select(Process).where(Process.id == process_id))
    process = result.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Процесс не найден")
    process.is_active = False
