from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Literal
from uuid import uuid4

from .models import JobState, ResearchEvent


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ResearchJob:
    job_id: str
    status: JobState = "queued"
    events: list[ResearchEvent] = field(default_factory=list)
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, ResearchJob] = {}
        self._lock = Lock()

    def create(self) -> ResearchJob:
        with self._lock:
            job = ResearchJob(job_id=str(uuid4()))
            self._jobs[job.job_id] = job
            return job

    def get(self, job_id: str) -> ResearchJob | None:
        with self._lock:
            return self._jobs.get(job_id)

    def set_status(self, job_id: str, status: JobState, error: str | None = None) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.status = status
            job.error = error
            job.updated_at = utc_now()

    def set_result(self, job_id: str, result: dict[str, Any]) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.result = result
            job.status = "completed"
            job.updated_at = utc_now()

    def add_event(
        self,
        job_id: str,
        stage: str,
        status: Literal["pending", "running", "completed", "failed", "skipped"],
        message: str,
        payload: dict[str, Any] | None = None,
    ) -> ResearchEvent:
        with self._lock:
            job = self._jobs[job_id]
            event = ResearchEvent(
                id=len(job.events) + 1,
                stage=stage,
                status=status,
                message=message,
                payload=payload or {},
                timestamp=utc_now(),
            )
            job.events.append(event)
            job.updated_at = utc_now()
            return event


job_store = JobStore()
