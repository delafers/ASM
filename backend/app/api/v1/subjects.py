import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.deps import AdminRequired, CurrentUser, DbDep, ManagerOrAdmin
from app.models.subject import Subject
from app.schemas.subject import SubjectCreate, SubjectRead, SubjectUpdate

router = APIRouter(prefix="/subjects", tags=["Subjects"])


@router.post("/", response_model=SubjectRead, status_code=status.HTTP_201_CREATED)
async def create_subject(body: SubjectCreate, db: DbDep, _: ManagerOrAdmin):
    subject = Subject(
        name=body.name,
        subject_type=body.subject_type,
        external_id=body.external_id,
        metadata_=body.metadata_,
    )
    db.add(subject)
    await db.flush()
    await db.refresh(subject)
    return subject


@router.get("/", response_model=list[SubjectRead])
async def list_subjects(
    db: DbDep,
    _: CurrentUser,
    subject_type: str | None = Query(None),
    active_only: bool = Query(True),
    external_id: str | None = Query(None),
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
):
    q = select(Subject)
    if subject_type:
        q = q.where(Subject.subject_type == subject_type)
    if active_only:
        q = q.where(Subject.is_active.is_(True))
    if external_id:
        q = q.where(Subject.external_id == external_id)
    q = q.order_by(Subject.created_at.desc()).limit(limit).offset(offset)
    result = await db.execute(q)
    return result.scalars().all()


@router.get("/{subject_id}", response_model=SubjectRead)
async def get_subject(subject_id: uuid.UUID, db: DbDep, _: CurrentUser):
    result = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = result.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=404, detail="Субъект не найден")
    return subject


@router.patch("/{subject_id}", response_model=SubjectRead)
async def update_subject(
    subject_id: uuid.UUID,
    body: SubjectUpdate,
    db: DbDep,
    _: ManagerOrAdmin,
):
    result = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = result.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=404, detail="Субъект не найден")

    update_data = body.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(subject, field, value)

    await db.flush()
    await db.refresh(subject)
    return subject


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_subject(subject_id: uuid.UUID, db: DbDep, _: AdminRequired):
    result = await db.execute(select(Subject).where(Subject.id == subject_id))
    subject = result.scalar_one_or_none()
    if not subject:
        raise HTTPException(status_code=404, detail="Субъект не найден")
    subject.is_active = False
