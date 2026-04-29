"""
Управление этапами процесса.

При добавлении этапа:
  1. Сдвигаем order_index у существующих этапов (если нужно).
  2. Создаём новый этап.
  3. Запускаем backfill всех записей прогресса.
  4. Создаём снимок версии процесса.

При удалении (деактивации) этапа:
  1. Помечаем is_active = False.
  2. Создаём снимок версии.
  (Данные в JSONB записей прогресса не трогаем — исторические данные сохраняются.)
"""

import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, update

from app.deps import AdminRequired, CurrentUser, DbDep
from app.models.process import Process
from app.models.stage import Stage
from app.schemas.stage import StageCreate, StageRead, StageReorder, StageUpdate
from app.services.progress_service import (
    backfill_on_stage_added,
    backfill_on_stage_removed,
    reorder_stage_backfill,
)

router = APIRouter(prefix="/processes/{process_id}/stages", tags=["Stages"])


async def _get_process_or_404(process_id: uuid.UUID, db) -> Process:
    result = await db.execute(select(Process).where(Process.id == process_id))
    process = result.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Процесс не найден")
    return process


@router.get("/", response_model=list[StageRead])
async def list_stages(
    process_id: uuid.UUID,
    db: DbDep,
    _: CurrentUser,
    include_inactive: bool = Query(False),
):
    q = select(Stage).where(Stage.process_id == process_id)
    if not include_inactive:
        q = q.where(Stage.is_active.is_(True))
    result = await db.execute(q.order_by(Stage.order_index))
    return result.scalars().all()


@router.post("/", response_model=StageRead, status_code=status.HTTP_201_CREATED)
async def add_stage(
    process_id: uuid.UUID,
    body: StageCreate,
    db: DbDep,
    actor: AdminRequired,
):
    process = await _get_process_or_404(process_id, db)

    # Сдвигаем все этапы начиная с body.order_index вниз (+1)
    await db.execute(
        update(Stage)
        .where(Stage.process_id == process_id, Stage.order_index >= body.order_index, Stage.is_active.is_(True))
        .values(order_index=Stage.order_index + 1)
    )

    stage = Stage(
        process_id=process_id,
        name=body.name,
        description=body.description,
        order_index=body.order_index,
        field_schema=[f.model_dump() for f in body.field_schema],
    )
    db.add(stage)
    await db.flush()

    updated = await backfill_on_stage_added(
        db, process, stage, actor,
        description=f"Добавлен этап '{body.name}' на позицию {body.order_index}"
    )

    await db.refresh(stage)
    return stage


@router.patch("/{stage_id}", response_model=StageRead)
async def update_stage(
    process_id: uuid.UUID,
    stage_id: uuid.UUID,
    body: StageUpdate,
    db: DbDep,
    _: AdminRequired,
):
    result = await db.execute(
        select(Stage).where(Stage.id == stage_id, Stage.process_id == process_id)
    )
    stage = result.scalar_one_or_none()
    if not stage:
        raise HTTPException(status_code=404, detail="Этап не найден")

    data = body.model_dump(exclude_none=True)
    if "field_schema" in data:
        data["field_schema"] = [f.model_dump() for f in (body.field_schema or [])]

    for field, value in data.items():
        setattr(stage, field, value)
    await db.flush()
    await db.refresh(stage)
    return stage


@router.patch("/{stage_id}/reorder", response_model=StageRead)
async def reorder_stage(
    process_id: uuid.UUID,
    stage_id: uuid.UUID,
    body: StageReorder,
    db: DbDep,
    actor: AdminRequired,
):
    process = await _get_process_or_404(process_id, db)

    result = await db.execute(
        select(Stage).where(Stage.id == stage_id, Stage.process_id == process_id)
    )
    stage = result.scalar_one_or_none()
    if not stage:
        raise HTTPException(status_code=404, detail="Этап не найден")

    old_idx = stage.order_index
    new_idx = body.new_order_index

    if old_idx == new_idx:
        return stage

    if new_idx > old_idx:
        # Тянем вверх — сдвигаем промежуточные этапы вниз (-1)
        await db.execute(
            update(Stage)
            .where(
                Stage.process_id == process_id,
                Stage.order_index > old_idx,
                Stage.order_index <= new_idx,
                Stage.is_active.is_(True),
            )
            .values(order_index=Stage.order_index - 1)
        )
    else:
        # Тянем вниз — сдвигаем промежуточные этапы вверх (+1)
        await db.execute(
            update(Stage)
            .where(
                Stage.process_id == process_id,
                Stage.order_index >= new_idx,
                Stage.order_index < old_idx,
                Stage.is_active.is_(True),
            )
            .values(order_index=Stage.order_index + 1)
        )

    stage.order_index = new_idx
    await db.flush()

    await reorder_stage_backfill(
        db, process, actor,
        description=body.change_description or f"Этап '{stage.name}': {old_idx} → {new_idx}"
    )

    await db.refresh(stage)
    return stage


@router.delete("/{stage_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_stage(
    process_id: uuid.UUID,
    stage_id: uuid.UUID,
    db: DbDep,
    actor: AdminRequired,
):
    process = await _get_process_or_404(process_id, db)

    result = await db.execute(
        select(Stage).where(Stage.id == stage_id, Stage.process_id == process_id)
    )
    stage = result.scalar_one_or_none()
    if not stage:
        raise HTTPException(status_code=404, detail="Этап не найден")

    stage.is_active = False
    await db.flush()

    await backfill_on_stage_removed(
        db, process, stage_id, actor,
        description=f"Деактивирован этап '{stage.name}'"
    )
