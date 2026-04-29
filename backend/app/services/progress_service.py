"""
Сервис управления прогрессом и версионирования процессов.

Ключевая логика: автоматический backfill при добавлении/удалении/перемещении этапа.

Правило backfill:
  При вставке нового этапа на позицию N:
    - если субъект уже завершил хотя бы один этап с order_index > N → новый этап = true (auto_filled)
    - иначе → новый этап = false

  При удалении этапа: ключ stage_id просто остаётся в JSONB (исторические данные сохраняются).
  При перемещении: правило backfill пересчитывается от нового порядка.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.process import Process
from app.models.process_version import ProcessVersion
from app.models.progress import ProgressEntry
from app.models.stage import Stage
from app.models.user import User


# ── helpers ───────────────────────────────────────────────────────────────────

def _empty_stage_slot(completed: bool = False, auto_filled: bool = False) -> dict:
    return {
        "completed": completed,
        "completed_at": datetime.now(timezone.utc).isoformat() if completed else None,
        "completed_by": None,
        "auto_filled": auto_filled,
        "data": {},
    }


async def _ordered_stages(db: AsyncSession, process_id: uuid.UUID) -> list[Stage]:
    result = await db.execute(
        select(Stage)
        .where(Stage.process_id == process_id, Stage.is_active.is_(True))
        .order_by(Stage.order_index)
    )
    return list(result.scalars().all())


async def _all_entries(db: AsyncSession, process_id: uuid.UUID) -> list[ProgressEntry]:
    result = await db.execute(
        select(ProgressEntry).where(ProgressEntry.process_id == process_id)
    )
    return list(result.scalars().all())


async def _snapshot_version(
    db: AsyncSession,
    process: Process,
    stages: list[Stage],
    actor: User,
    description: str | None,
) -> ProcessVersion:
    """Сохраняет снимок порядка этапов и инкрементирует версию процесса."""
    new_version = process.current_version + 1
    pv = ProcessVersion(
        process_id=process.id,
        version_number=new_version,
        stage_order=[str(s.id) for s in stages],
        change_description=description,
        changed_by=actor.id,
    )
    db.add(pv)
    process.current_version = new_version
    return pv


# ── public API ────────────────────────────────────────────────────────────────

async def init_progress_entry(
    db: AsyncSession,
    subject_id: uuid.UUID,
    process_id: uuid.UUID,
) -> ProgressEntry:
    """Создаёт запись прогресса для пары (subject, process). Все этапы = false."""
    stages = await _ordered_stages(db, process_id)
    process_result = await db.execute(select(Process).where(Process.id == process_id))
    process = process_result.scalar_one()

    stage_data: dict[str, dict] = {
        str(s.id): _empty_stage_slot(completed=False) for s in stages
    }

    entry = ProgressEntry(
        subject_id=subject_id,
        process_id=process_id,
        process_version=process.current_version,
        stage_data=stage_data,
    )
    db.add(entry)
    return entry


async def update_stage_progress(
    db: AsyncSession,
    entry: ProgressEntry,
    stage_id: uuid.UUID,
    completed: bool,
    data: dict,
    actor: User,
) -> ProgressEntry:
    """Обновляет статус одного этапа в записи прогресса."""
    stage_key = str(stage_id)
    current = entry.stage_data.copy()

    slot = current.get(stage_key, _empty_stage_slot())
    slot["completed"] = completed
    slot["completed_at"] = datetime.now(timezone.utc).isoformat() if completed else None
    slot["completed_by"] = str(actor.id)
    slot["auto_filled"] = False
    slot["data"] = data

    current[stage_key] = slot
    entry.stage_data = current
    return entry


async def backfill_on_stage_added(
    db: AsyncSession,
    process: Process,
    new_stage: Stage,
    actor: User,
    description: str | None = None,
) -> int:
    """
    Вызывается после добавления нового этапа.
    Обновляет все существующие записи прогресса по правилу:
      - субъект прошёл этап после нового → auto_filled = true
      - не прошёл → false
    Возвращает количество обновлённых записей.
    """
    stages = await _ordered_stages(db, process.id)
    entries = await _all_entries(db, process.id)

    # Этапы с order_index > нового (те, которые идут после)
    later_stage_ids = {
        str(s.id) for s in stages if s.order_index > new_stage.order_index
    }

    updated = 0
    for entry in entries:
        data = dict(entry.stage_data)
        stage_key = str(new_stage.id)

        if stage_key in data:
            # Этап уже есть (не должно быть, но на всякий случай)
            continue

        subject_passed_later = any(
            data.get(sid, {}).get("completed", False) for sid in later_stage_ids
        )

        data[stage_key] = _empty_stage_slot(
            completed=subject_passed_later, auto_filled=subject_passed_later
        )
        entry.stage_data = data
        entry.process_version = process.current_version
        updated += 1

    await _snapshot_version(db, process, stages, actor, description)
    return updated


async def backfill_on_stage_removed(
    db: AsyncSession,
    process: Process,
    removed_stage_id: uuid.UUID,
    actor: User,
    description: str | None = None,
) -> None:
    """
    При деактивации этапа его ключ остаётся в JSONB исторически.
    Просто создаём новую версию с актуальным списком этапов.
    """
    stages = await _ordered_stages(db, process.id)
    entries = await _all_entries(db, process.id)

    for entry in entries:
        entry.process_version = process.current_version

    await _snapshot_version(db, process, stages, actor, description)


async def reorder_stage_backfill(
    db: AsyncSession,
    process: Process,
    actor: User,
    description: str | None = None,
) -> int:
    """
    Полный пересчёт auto_filled для всех записей прогресса после изменения порядка этапов.
    Правило: если среди этапов ПОСЛЕ данного есть хоть один завершённый вручную → авто-заполнить.
    """
    stages = await _ordered_stages(db, process.id)
    entries = await _all_entries(db, process.id)
    stage_id_to_order = {str(s.id): s.order_index for s in stages}

    updated = 0
    for entry in entries:
        data = dict(entry.stage_data)

        for stage in stages:
            sid = str(stage.id)
            if sid not in data:
                data[sid] = _empty_stage_slot()

            slot = data[sid]
            if slot.get("auto_filled") or not slot.get("completed"):
                # Пересчитываем только авто-заполненные и незавершённые
                later_ids = {
                    k for k, order in stage_id_to_order.items() if order > stage.order_index
                }
                passed_later = any(
                    data.get(lid, {}).get("completed", False)
                    and not data.get(lid, {}).get("auto_filled", False)
                    for lid in later_ids
                )
                slot["completed"] = passed_later
                slot["auto_filled"] = passed_later
                slot["completed_at"] = (
                    datetime.now(timezone.utc).isoformat() if passed_later else None
                )
                data[sid] = slot

        entry.stage_data = data
        entry.process_version = process.current_version
        updated += 1

    await _snapshot_version(db, process, stages, actor, description)
    return updated


async def get_progress_detailed(
    db: AsyncSession,
    entry: ProgressEntry,
) -> dict:
    """Собирает детализированный вид прогресса с раскрытыми названиями этапов."""
    stages = await _ordered_stages(db, entry.process_id)
    process_result = await db.execute(select(Process).where(Process.id == entry.process_id))
    process = process_result.scalar_one()

    snapshots = []
    for stage in stages:
        sid = str(stage.id)
        slot = entry.stage_data.get(sid, _empty_stage_slot())
        snapshots.append({
            "stage_id": stage.id,
            "stage_name": stage.name,
            "stage_order": stage.order_index,
            "completed": slot.get("completed", False),
            "completed_at": slot.get("completed_at"),
            "completed_by": slot.get("completed_by"),
            "auto_filled": slot.get("auto_filled", False),
            "data": slot.get("data", {}),
        })

    total = len(snapshots)
    done = sum(1 for s in snapshots if s["completed"])
    return {
        "id": entry.id,
        "subject_id": entry.subject_id,
        "process_id": entry.process_id,
        "process_name": process.name,
        "process_version": entry.process_version,
        "stages": snapshots,
        "total_stages": total,
        "completed_stages": done,
        "completion_percent": round(done / total * 100, 1) if total else 0.0,
        "created_at": entry.created_at,
        "updated_at": entry.updated_at,
    }
