from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse

from .config import get_settings
from .job_store import job_store
from .models import ClarifyRequest, ClarifyResponse, JobCreatedResponse, JobStatusResponse, ResearchRunRequest
from .research_workflow import DeepResearchWorkflow


settings = get_settings()
app = FastAPI(title="Deep Research Lab API", version="0.1.0")
executor = ThreadPoolExecutor(max_workers=2)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def build_workflow() -> DeepResearchWorkflow:
    try:
        return DeepResearchWorkflow(settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/research/clarify", response_model=ClarifyResponse)
def clarify(payload: ClarifyRequest) -> ClarifyResponse:
    workflow = build_workflow()
    questions = workflow.clarify(payload.research_request, payload.number_of_questions)
    return ClarifyResponse(clarifying_questions=questions)


@app.post("/api/research/run", response_model=JobCreatedResponse)
def run_research(payload: ResearchRunRequest) -> JobCreatedResponse:
    job = job_store.create()
    job_store.add_event(job.job_id, "queued", "pending", "Research job queued.")
    executor.submit(_run_job, job.job_id, payload)
    return JobCreatedResponse(job_id=job.job_id, status=job.status)


@app.get("/api/research/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str) -> JobStatusResponse:
    job = job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Research job not found")
    return JobStatusResponse(
        job_id=job.job_id,
        status=job.status,
        events=job.events,
        result=job.result,
        error=job.error,
    )


@app.get("/api/research/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    if job_store.get(job_id) is None:
        raise HTTPException(status_code=404, detail="Research job not found")

    async def event_stream():
        last_index = 0
        while True:
            job = job_store.get(job_id)
            if job is None:
                break

            events = job.events[last_index:]
            for event in events:
                yield f"data: {event.model_dump_json()}\n\n"
            last_index += len(events)

            if job.status in {"completed", "failed"}:
                yield f"event: done\ndata: {json.dumps({'status': job.status})}\n\n"
                break

            await asyncio.sleep(0.75)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/research/{job_id}/artifact")
def get_artifact(job_id: str) -> FileResponse:
    artifact_path = Path(settings.artifact_dir) / f"{job_id}.json"
    if not artifact_path.exists():
        raise HTTPException(status_code=404, detail="Research artifact not found")
    return FileResponse(artifact_path, media_type="application/json", filename=f"research-{job_id}.json")


def _run_job(job_id: str, payload: ResearchRunRequest) -> None:
    job_store.set_status(job_id, "running")
    job_store.add_event(job_id, "start", "running", "Research workflow started.")

    def emit(stage: str, status: str, message: str, event_payload: dict | None = None) -> None:
        job_store.add_event(job_id, stage, status, message, event_payload)

    try:
        workflow = DeepResearchWorkflow(settings)
        result = workflow.run(
            research_request=payload.research_request,
            budget_name=payload.budget,
            clarifying_questions_and_answers=payload.clarifying_questions_and_answers,
            emit=emit,
        )
        _write_artifact(job_id, result)
        job_store.add_event(job_id, "complete", "completed", "Research job completed.")
        job_store.set_result(job_id, result)
    except Exception as exc:
        job_store.set_status(job_id, "failed", str(exc))
        job_store.add_event(job_id, "error", "failed", "Research job failed.", {"error": str(exc)})


def _write_artifact(job_id: str, result: dict) -> None:
    artifact_dir = Path(settings.artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifact_dir / f"{job_id}.json"
    artifact_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
