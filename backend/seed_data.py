"""
Сидер: этапы, субъекты и прогресс из response.json.

Запуск:
    python seed_data.py              # в существующий PROCESS_ID (см. ниже)
    python seed_data.py --new-process "Название курса"   # новый процесс + сид

──────────────────────────────────────────────────────────────────────────────
Как поменять ПОРЯДОК этапов (уже созданных в БД)
──────────────────────────────────────────────────────────────────────────────
Через API (роль admin). Этапы нумеруются с 0: первый этап = order_index 0.

1) Узнай id этапов:
   GET /api/v1/processes/{process_id}/stages/

2) Переставь этап (подставь stage_id и желаемую позицию new_order_index):
   PATCH /api/v1/processes/{process_id}/stages/{stage_id}/reorder
   Body JSON: { "new_order_index": 2, "change_description": "..." }

После reorder сервис пересчитает auto_filled в progress_entries и создаст process_versions.

Swagger: http://127.0.0.1:8000/docs → Stages → reorder

──────────────────────────────────────────────────────────────────────────────
Новый процесс через API (без скрипта)
──────────────────────────────────────────────────────────────────────────────
1) POST /api/v1/processes/   (нужен admin)
   { "name": "...", "description": null, "subject_type": "student" }

2) Для каждого этапа по порядку (0, 1, 2, …):
   POST /api/v1/processes/{process_id}/stages/
   { "name": "Регистрация", "order_index": 0, "field_schema": [] }

3) Прогресс по субъектам:
   POST /api/v1/subjects/ …
   POST /api/v1/progress/ { "subject_id", "process_id" }
   PATCH /api/v1/progress/{entry_id}/stage/{stage_id} …

Скрипт ниже удобнее для массовой загрузки из JSON.

──────────────────────────────────────────────────────────────────────────────
Важно про seed_data.py и «убрал этап из JSON»
──────────────────────────────────────────────────────────────────────────────
Если этапы УЖЕ вставлены в процесс, повторный запуск НЕ пересоздаёт этапы
(см. проверку COUNT(*) FROM stages). Чтобы применить новый список этапов:

  • Вариант A: создай НОВЫЙ процесс (--new-process) и новый JSON с нужным
    числом этапов и массивов в students_data (длины должны совпадать).

  • Вариант B: в существующем процессе правь через API: добавить этап POST,
    убрать — DELETE (деактивация), порядок — PATCH reorder.

Поле stages в JSON (массив строк) задаёт имена и ПОРЯДОК этапов при первой вставке.
Если stages в JSON нет — используется STAGE_NAMES в этом файле.
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import psycopg2
import psycopg2.extras

# ── Конфигурация по умолчанию ─────────────────────────────────────────────────
DB_DSN = "postgresql://postgres:Alpine12@localhost:5432/bpm_db"
JSON_PATH = Path(r"C:\Users\user\Downloads\Telegram Desktop\response.json")

# Существующий процесс (если не передан --new-process)
PROCESS_ID = "3c0a3e1b-e51d-43c2-bdef-009f741def30"
ACTOR_ID = "0c1edf79-35f2-411a-9956-ec12fd2c12c6"  # пользователь-админ (created_by / completed_by)

STAGE_NAMES_FALLBACK = [
    "Регистрация",
    "Подача документов",
    "Выполнение задания 1",
    "Выполнение задания 2",
    "Допуск к тесту",
    "Успешное прохождение теста",
    "Получение удостоверения о повышении квалификации",
]

SUBJECT_TYPE = "student"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def resolve_stage_names(data: dict) -> list[str]:
    raw = data.get("stages")
    if isinstance(raw, list) and raw and all(isinstance(x, str) for x in raw):
        return list(raw)
    return list(STAGE_NAMES_FALLBACK)


def main() -> int:
    parser = argparse.ArgumentParser(description="Сид из response.json")
    parser.add_argument(
        "--new-process",
        metavar="NAME",
        help="Создать новый процесс с этим именем и залить в него данные",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=JSON_PATH,
        help="Путь к JSON",
    )
    parser.add_argument(
        "--process-id",
        help="UUID существующего процесса (если не --new-process)",
    )
    args = parser.parse_args()

    json_path: Path = args.json
    if not json_path.is_file():
        print(f"Файл не найден: {json_path}", file=sys.stderr)
        return 1

    data = json.loads(json_path.read_text(encoding="utf-8"))
    students_data: dict[str, list[int]] = data["students_data"]
    stage_names = resolve_stage_names(data)
    n_stages = len(stage_names)

    conn = psycopg2.connect(DB_DSN)
    psycopg2.extras.register_uuid()
    cur = conn.cursor()

    process_id: str
    if args.new_process:
        process_id = str(uuid.uuid4())
        cur.execute(
            """
            INSERT INTO processes (id, name, description, subject_type, current_version, is_active, created_by, created_at, updated_at)
            VALUES (%s, %s, NULL, %s, 1, true, %s, NOW(), NOW())
            """,
            (process_id, args.new_process, SUBJECT_TYPE, ACTOR_ID),
        )
        print(f"[0] Новый процесс: {args.new_process}")
        print(f"    id = {process_id}")
    else:
        process_id = args.process_id or PROCESS_ID

    # ── 1. Этапы ────────────────────────────────────────────────────────────
    print(f"[1/4] Этапы ({n_stages} шт.)...")

    cur.execute(
        "SELECT COUNT(*) FROM stages WHERE process_id = %s AND is_active = true",
        (process_id,),
    )
    existing = cur.fetchone()[0]

    if existing > 0:
        print("      Этапы уже есть — пропуск вставки (порядок меняй через API reorder).")
        cur.execute(
            """
            SELECT id FROM stages
            WHERE process_id = %s AND is_active = true
            ORDER BY order_index
            """,
            (process_id,),
        )
        stage_ids = [str(row[0]) for row in cur.fetchall()]
        if len(stage_ids) != n_stages:
            print(
                f"      ВНИМАНИЕ: в БД {len(stage_ids)} этапов, в JSON {n_stages}. "
                "Прогресс маппится по индексу k < min(оба).",
                file=sys.stderr,
            )
    else:
        stage_ids = []
        for idx, name in enumerate(stage_names):
            sid = str(uuid.uuid4())
            stage_ids.append(sid)
            cur.execute(
                """
                INSERT INTO stages (id, process_id, name, order_index, field_schema, is_active, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, true, NOW(), NOW())
                """,
                (sid, process_id, name, idx, json.dumps([])),
            )
            print(f"      [{idx}] {name}  -> {sid}")

    # ── 2. Версия процесса ────────────────────────────────────────────────────
    print("[2/4] Снимок process_versions...")
    cur.execute("SELECT current_version FROM processes WHERE id = %s", (process_id,))
    row = cur.fetchone()
    if not row:
        print("Процесс не найден", file=sys.stderr)
        conn.rollback()
        return 1
    current_ver = row[0]
    new_version = current_ver + 1
    pv_id = str(uuid.uuid4())
    cur.execute(
        """
        INSERT INTO process_versions
            (id, process_id, version_number, stage_order, change_description, changed_by, created_at, updated_at)
        VALUES (%s, %s, %s, %s::jsonb, %s, %s, NOW(), NOW())
        """,
        (
            pv_id,
            process_id,
            new_version,
            json.dumps(stage_ids),
            "seed_data.py",
            ACTOR_ID,
        ),
    )
    cur.execute(
        "UPDATE processes SET current_version = %s WHERE id = %s",
        (new_version, process_id),
    )
    print(f"      Версия: {current_ver} -> {new_version}")

    # ── 3. Субъекты ───────────────────────────────────────────────────────────
    print(f"[3/4] Субъекты ({len(students_data)})...")
    cur.execute(
        "SELECT external_id FROM subjects WHERE subject_type = %s AND external_id IS NOT NULL",
        (SUBJECT_TYPE,),
    )
    existing_ext = {row[0] for row in cur.fetchall()}

    ext_id_to_subject_id: dict[str, str] = {}
    if existing_ext:
        cur.execute(
            "SELECT external_id, id FROM subjects WHERE subject_type = %s AND external_id = ANY(%s)",
            (SUBJECT_TYPE, list(existing_ext)),
        )
        ext_id_to_subject_id = {row[0]: str(row[1]) for row in cur.fetchall()}

    inserted_subjects = 0
    for ext_id in students_data:
        if ext_id in existing_ext:
            continue
        subj_id = str(uuid.uuid4())
        ext_id_to_subject_id[ext_id] = subj_id
        cur.execute(
            """
            INSERT INTO subjects (id, name, subject_type, external_id, metadata, is_active, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s::jsonb, true, NOW(), NOW())
            """,
            (
                subj_id,
                f"Студент {ext_id[:8]}",
                SUBJECT_TYPE,
                ext_id,
                json.dumps({}),
            ),
        )
        inserted_subjects += 1

    print(f"      Новых субъектов: {inserted_subjects}")

    # ── 4. Прогресс ───────────────────────────────────────────────────────────
    print("[4/4] progress_entries...")
    cur.execute("SELECT current_version FROM processes WHERE id = %s", (process_id,))
    proc_version = cur.fetchone()[0]

    cur.execute(
        "SELECT subject_id FROM progress_entries WHERE process_id = %s",
        (process_id,),
    )
    existing_progress_subjects = {str(row[0]) for row in cur.fetchall()}

    inserted_progress = 0
    skipped_progress = 0

    for ext_id, flags in students_data.items():
        subj_id = ext_id_to_subject_id.get(ext_id)
        if not subj_id:
            print(f"      WARN: субъект {ext_id} пропуск", file=sys.stderr)
            continue
        if subj_id in existing_progress_subjects:
            skipped_progress += 1
            continue

        stage_data: dict[str, dict] = {}
        for k in range(len(stage_ids)):
            completed = bool(flags[k]) if k < len(flags) else False
            stage_data[stage_ids[k]] = {
                "completed": completed,
                "completed_at": now_iso() if completed else None,
                "completed_by": ACTOR_ID if completed else None,
                "auto_filled": False,
                "data": {},
            }

        if len(flags) != len(stage_ids):
            print(
                f"      WARN: {ext_id}: в JSON {len(flags)} флагов, этапов в процессе {len(stage_ids)}",
                file=sys.stderr,
            )

        entry_id = str(uuid.uuid4())
        cur.execute(
            """
            INSERT INTO progress_entries
                (id, subject_id, process_id, process_version, stage_data, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s::jsonb, NOW(), NOW())
            """,
            (entry_id, subj_id, process_id, proc_version, json.dumps(stage_data)),
        )
        inserted_progress += 1

    print(f"      Вставлено прогресса: {inserted_progress}, пропущено (уже есть): {skipped_progress}")

    conn.commit()
    cur.close()
    conn.close()
    print(f"\nprocess_id = {process_id}")
    print("GET /api/v1/analytics/processes/{id}/funnel")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
