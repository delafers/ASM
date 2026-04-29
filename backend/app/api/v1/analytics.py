"""
Аналитика воронки процесса.

Считает те же метрики, что и make_efficiency_active_stages.py,
но прямо из JSONB progress_entries — без дополнительных таблиц.

Формулы (c = кол-во субъектов, n = кол-во активных этапов):
  stage_eff[k]  = stage_counts[k] / c × 100
  P1            = Σ stage_eff[k] / n          — средняя заполненность воронки
  P2            = all_completed / c × 100     — % прошедших ВСЕ этапы
  a1 = P1 / P2                                — относительное отклонение
  a2 = P1 − P2                                — абсолютное отклонение
  conversion[k] = stage_eff[k] / stage_eff[k−1] × 100
  bottleneck    = argmin(stage_eff)
"""

import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import CurrentUser, DbDep
from app.models.process import Process
from app.models.progress import ProgressEntry
from app.models.stage import Stage
from app.models.subject import Subject

router = APIRouter(prefix="/analytics", tags=["Analytics"])


# ── Response schemas ───────────────────────────────────────────────────────────

class StageEfficiency(BaseModel):
    stage_id: uuid.UUID
    stage_name: str
    order_index: int
    completed_count: int
    total_subjects: int
    efficiency_pct: float
    conversion_from_prev_pct: Optional[float] = None


class FunnelMetrics(BaseModel):
    process_id: uuid.UUID
    process_name: str
    total_subjects: int
    n_stages: int
    P1: float
    P2: float
    a1: Optional[float] = None
    a2: float
    bottleneck_stage_id: Optional[uuid.UUID] = None
    bottleneck_stage_name: Optional[str] = None
    bottleneck_efficiency_pct: Optional[float] = None
    stages: list[StageEfficiency]


class ProcessSummary(BaseModel):
    process_id: uuid.UUID
    process_name: str
    subject_type: str
    total_subjects: int
    P1: float
    P2: float
    a1: Optional[float] = None
    a2: float
    bottleneck_stage_name: Optional[str] = None


# ── helpers ────────────────────────────────────────────────────────────────────

def _compute_funnel(
    stages: list[Stage],
    entries: list[ProgressEntry],
) -> tuple[list[int], float, float, Optional[float], float]:
    """
    Возвращает (stage_counts, P1, P2, a1, a2).
    """
    n = len(stages)
    c = len(entries)
    stage_ids = [str(s.id) for s in stages]

    stage_counts = [0] * n
    all_completed = 0

    for entry in entries:
        data = entry.stage_data or {}
        flags = [bool(data.get(sid, {}).get("completed", False)) for sid in stage_ids]
        for k, flag in enumerate(flags):
            if flag:
                stage_counts[k] += 1
        if all(flags):
            all_completed += 1

    stage_eff = [(stage_counts[k] / c) * 100.0 for k in range(n)]
    P1 = sum(stage_eff) / n
    P2 = (all_completed / c) * 100.0
    a1: Optional[float] = (P1 / P2) if P2 > 0 else None
    a2 = P1 - P2
    return stage_counts, P1, P2, a1, a2


# ── Funnel endpoint ────────────────────────────────────────────────────────────

@router.get("/processes/{process_id}/funnel", response_model=FunnelMetrics)
async def get_funnel_metrics(
    process_id: uuid.UUID,
    db: DbDep,
    _: CurrentUser,
    subject_type: str | None = Query(None, description="Фильтр по типу субъекта"),
):
    """
    Метрики воронки для одного процесса:
    P1, P2, a1, a2, эффективность каждого этапа, конверсии, узкое место.
    """
    proc_r = await db.execute(select(Process).where(Process.id == process_id))
    process = proc_r.scalar_one_or_none()
    if not process:
        raise HTTPException(status_code=404, detail="Процесс не найден")

    stages_r = await db.execute(
        select(Stage)
        .where(Stage.process_id == process_id, Stage.is_active.is_(True))
        .order_by(Stage.order_index)
    )
    stages: list[Stage] = list(stages_r.scalars().all())
    if not stages:
        raise HTTPException(status_code=422, detail="У процесса нет активных этапов")

    entries_q = select(ProgressEntry).where(ProgressEntry.process_id == process_id)

    if subject_type:
        allowed_r = await db.execute(
            select(Subject.id).where(
                Subject.subject_type == subject_type,
                Subject.is_active.is_(True),
            )
        )
        allowed_ids = {row[0] for row in allowed_r.all()}
        entries_r = await db.execute(entries_q)
        entries = [e for e in entries_r.scalars().all() if e.subject_id in allowed_ids]
    else:
        entries_r = await db.execute(entries_q)
        entries = list(entries_r.scalars().all())

    if not entries:
        raise HTTPException(status_code=422, detail="Нет записей прогресса для этого процесса")

    n = len(stages)
    c = len(entries)
    stage_ids = [str(s.id) for s in stages]
    stage_counts, P1, P2, a1, a2 = _compute_funnel(stages, entries)
    stage_eff = [(stage_counts[k] / c) * 100.0 for k in range(n)]

    bottleneck_k = int(min(range(n), key=lambda k: stage_eff[k]))

    stage_items = []
    for k in range(n):
        conv = None
        if k > 0 and stage_eff[k - 1] > 0:
            conv = round(stage_eff[k] / stage_eff[k - 1] * 100, 2)
        elif k > 0:
            conv = 0.0
        stage_items.append(StageEfficiency(
            stage_id=stages[k].id,
            stage_name=stages[k].name,
            order_index=stages[k].order_index,
            completed_count=stage_counts[k],
            total_subjects=c,
            efficiency_pct=round(stage_eff[k], 2),
            conversion_from_prev_pct=conv,
        ))

    return FunnelMetrics(
        process_id=process.id,
        process_name=process.name,
        total_subjects=c,
        n_stages=n,
        P1=round(P1, 4),
        P2=round(P2, 4),
        a1=round(a1, 4) if a1 is not None else None,
        a2=round(a2, 4),
        bottleneck_stage_id=stages[bottleneck_k].id,
        bottleneck_stage_name=stages[bottleneck_k].name,
        bottleneck_efficiency_pct=round(stage_eff[bottleneck_k], 2),
        stages=stage_items,
    )


# ── Summary across all processes ───────────────────────────────────────────────

@router.get("/processes/summary", response_model=list[ProcessSummary])
async def get_all_processes_summary(
    db: DbDep,
    _: CurrentUser,
    active_only: bool = Query(True),
):
    """
    Сводная таблица P1/P2/a1/a2 по всем процессам — удобно для дашборда.
    """
    q = select(Process)
    if active_only:
        q = q.where(Process.is_active.is_(True))
    proc_r = await db.execute(q)
    processes = list(proc_r.scalars().all())

    result = []
    for process in processes:
        stages_r = await db.execute(
            select(Stage)
            .where(Stage.process_id == process.id, Stage.is_active.is_(True))
            .order_by(Stage.order_index)
        )
        stages = list(stages_r.scalars().all())
        if not stages:
            continue

        entries_r = await db.execute(
            select(ProgressEntry).where(ProgressEntry.process_id == process.id)
        )
        entries = list(entries_r.scalars().all())
        if not entries:
            continue

        n = len(stages)
        c = len(entries)
        stage_counts, P1, P2, a1, a2 = _compute_funnel(stages, entries)
        stage_eff = [(stage_counts[k] / c) * 100.0 for k in range(n)]
        bottleneck_k = int(min(range(n), key=lambda k: stage_eff[k]))

        result.append(ProcessSummary(
            process_id=process.id,
            process_name=process.name,
            subject_type=process.subject_type,
            total_subjects=c,
            P1=round(P1, 4),
            P2=round(P2, 4),
            a1=round(a1, 4) if a1 is not None else None,
            a2=round(a2, 4),
            bottleneck_stage_name=stages[bottleneck_k].name,
        ))

    return result


# ── Stage-level drilldown ──────────────────────────────────────────────────────

class StageDrilldown(BaseModel):
    stage_id: uuid.UUID
    stage_name: str
    order_index: int
    completed_count: int
    not_completed_count: int
    auto_filled_count: int
    efficiency_pct: float
    conversion_from_prev_pct: Optional[float] = None


@router.get("/processes/{process_id}/stages-drilldown", response_model=list[StageDrilldown])
async def get_stages_drilldown(
    process_id: uuid.UUID,
    db: DbDep,
    _: CurrentUser,
):
    """
    Детализация по каждому этапу: сколько завершено вручную,
    сколько автозаполнено (при вставке нового этапа), сколько не пройдено.
    Позволяет отличить «реально пройденные» от «backfill-заполненных».
    """
    proc_r = await db.execute(select(Process).where(Process.id == process_id))
    if not proc_r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Процесс не найден")

    stages_r = await db.execute(
        select(Stage)
        .where(Stage.process_id == process_id, Stage.is_active.is_(True))
        .order_by(Stage.order_index)
    )
    stages: list[Stage] = list(stages_r.scalars().all())

    entries_r = await db.execute(
        select(ProgressEntry).where(ProgressEntry.process_id == process_id)
    )
    entries: list[ProgressEntry] = list(entries_r.scalars().all())

    if not entries:
        return []

    c = len(entries)
    n = len(stages)
    stage_ids = [str(s.id) for s in stages]

    completed_counts = [0] * n
    auto_filled_counts = [0] * n

    for entry in entries:
        data = entry.stage_data or {}
        for k, sid in enumerate(stage_ids):
            slot = data.get(sid, {})
            if slot.get("completed"):
                completed_counts[k] += 1
            if slot.get("auto_filled"):
                auto_filled_counts[k] += 1

    result = []
    prev_eff: Optional[float] = None
    for k in range(n):
        eff = (completed_counts[k] / c) * 100.0
        conv = round(eff / prev_eff * 100, 2) if prev_eff and prev_eff > 0 else None
        result.append(StageDrilldown(
            stage_id=stages[k].id,
            stage_name=stages[k].name,
            order_index=stages[k].order_index,
            completed_count=completed_counts[k],
            not_completed_count=c - completed_counts[k],
            auto_filled_count=auto_filled_counts[k],
            efficiency_pct=round(eff, 2),
            conversion_from_prev_pct=conv,
        ))
        prev_eff = eff

    return result
