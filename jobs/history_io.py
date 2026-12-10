from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from jobs.models import TaskRecord, TaskStatus, TaskType

HISTORY_SCHEMA_VERSION = 1
FINISHED_STATUSES = frozenset(
    {TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELLED}
)


def default_task_history_path() -> Path:
    return Path.home() / ".pdfforge" / "task_history.json"


def task_record_to_dict(task: TaskRecord) -> dict:
    return {
        "id": task.id,
        "type": task.type.value,
        "status": task.status.value,
        "input_path": task.input_path,
        "input_paths": list(task.input_paths),
        "output_path": task.output_path,
        "message": task.message,
        "params_summary": task.params_summary,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
        "progress_done": task.progress_done,
        "progress_total": task.progress_total,
    }


def task_record_from_dict(data: dict) -> TaskRecord:
    if not isinstance(data, dict):
        raise ValueError("task must be object")
    try:
        status = TaskStatus(data["status"])
        if status not in FINISHED_STATUSES:
            raise ValueError("status must be finished")
        input_paths_raw = data.get("input_paths") or []
        return TaskRecord(
            id=str(data["id"]),
            type=TaskType(data["type"]),
            status=status,
            input_path=str(data.get("input_path") or ""),
            output_path=str(data.get("output_path") or ""),
            created_at=float(data["created_at"]),
            message=str(data.get("message") or ""),
            started_at=None if data.get("started_at") is None else float(data["started_at"]),
            finished_at=None if data.get("finished_at") is None else float(data["finished_at"]),
            progress_done=data.get("progress_done"),
            progress_total=data.get("progress_total"),
            cancel_requested=False,
            input_paths=tuple(str(p) for p in input_paths_raw),
            params_summary=str(data.get("params_summary") or ""),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("invalid task record") from exc


def load_history_document(path: Path) -> list[TaskRecord]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("invalid JSON in history document") from exc
    if not isinstance(raw, dict) or raw.get("version") != HISTORY_SCHEMA_VERSION:
        raise ValueError("unsupported or invalid history document")
    tasks_raw = raw.get("tasks")
    if not isinstance(tasks_raw, list):
        raise ValueError("tasks must be a list")
    return [task_record_from_dict(item) for item in tasks_raw]


def write_history_document(path: Path, tasks: list[TaskRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    finished = [t for t in tasks if t.status in FINISHED_STATUSES]
    finished.sort(key=lambda t: t.finished_at or 0.0, reverse=True)
    payload = {
        "version": HISTORY_SCHEMA_VERSION,
        "tasks": [task_record_to_dict(t) for t in finished],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def quarantine_corrupt_history(path: Path, *, when: datetime | None = None) -> Path:
    stamp = (when or datetime.now()).strftime("%Y%m%d-%H%M%S")
    dest = path.with_name(f"task_history.bad.{stamp}.json")
    if dest.exists():
        n = 1
        while True:
            candidate = path.with_name(f"task_history.bad.{stamp}-{n}.json")
            if not candidate.exists():
                dest = candidate
                break
            n += 1
    path.replace(dest)
    return dest
