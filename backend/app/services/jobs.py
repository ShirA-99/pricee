"""In-memory store of comparison jobs; clients poll GET /api/compare/{id} while a job runs."""

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from datetime import UTC, datetime, timedelta
from typing import Any

from app.schemas import ComparisonJob, InputType, JobState

log = logging.getLogger(__name__)


class JobStore:
    def __init__(self, ttl_seconds: int = 3600) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._jobs: dict[str, ComparisonJob] = {}
        self._tasks: set[asyncio.Task] = set()

    def create(self, input_type: InputType, language: str = "en") -> ComparisonJob:
        self._prune()
        job = ComparisonJob(id=uuid.uuid4().hex, input_type=input_type, language=language)
        self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> ComparisonJob | None:
        return self._jobs.get(job_id)

    def start(self, job: ComparisonJob, work: Coroutine[Any, Any, None]) -> asyncio.Task:
        """Run the job in the background; an unexpected error fails the job instead of vanishing."""

        async def guarded() -> None:
            try:
                await work
            except Exception:
                log.exception("Comparison job %s crashed", job.id)
                job.state = JobState.FAILED
                job.error = "Something went wrong while comparing. Please try again."
                job.completed_at = datetime.now(UTC)

        task = asyncio.create_task(guarded())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    def _prune(self) -> None:
        cutoff = datetime.now(UTC) - self._ttl
        for job_id in [j.id for j in self._jobs.values() if j.created_at < cutoff]:
            del self._jobs[job_id]
