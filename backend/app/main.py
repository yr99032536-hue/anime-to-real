from __future__ import annotations

import shutil
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .scene_extractor import extract_scene_frames


ROOT_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = ROOT_DIR / "storage"
JOBS_DIR = STORAGE_DIR / "jobs"
JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()

app = FastAPI(title="Any2Real Studio API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5178",
        "http://localhost:5178",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
JOBS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=STORAGE_DIR), name="media")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/scenes/extract")
async def extract_scenes(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    sensitivity: int = Form(28),
    analysis_mode: str = Form("adaptive"),
) -> dict:
    if not video.filename:
        raise HTTPException(status_code=400, detail="영상 파일명이 비어 있습니다.")

    if analysis_mode not in {"fps24", "adaptive"}:
        raise HTTPException(status_code=400, detail="분석 모드는 fps24 또는 adaptive여야 합니다.")

    if sensitivity < 8 or sensitivity > 48:
        raise HTTPException(status_code=400, detail="감지 민감도는 8~48 사이여야 합니다.")

    job_id = uuid.uuid4().hex
    job_dir = JOBS_DIR / job_id
    frames_dir = job_dir / "frames"
    job_dir.mkdir(parents=True, exist_ok=True)

    extension = Path(video.filename).suffix.lower() or ".mp4"
    source_path = job_dir / f"source{extension}"

    try:
        with source_path.open("wb") as output:
            shutil.copyfileobj(video.file, output)
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"영상 저장 실패: {exc}") from exc
    finally:
        await video.close()

    _set_job(
        job_id,
        {
            "jobId": job_id,
            "status": "queued",
            "progress": 8,
            "message": "분석 대기 중",
            "sourceFilename": video.filename,
            "result": None,
        },
    )
    background_tasks.add_task(
        _run_scene_extraction,
        job_id,
        source_path,
        frames_dir,
        video.filename,
        sensitivity,
        analysis_mode,
    )

    return _get_job(job_id)


@app.get("/api/scenes/jobs/{job_id}")
def get_scene_job(job_id: str) -> dict[str, Any]:
    job = _get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    return job


def _run_scene_extraction(
    job_id: str,
    source_path: Path,
    frames_dir: Path,
    source_filename: str,
    sensitivity: int,
    analysis_mode: str,
) -> None:
    try:
        _update_job(job_id, status="running", progress=10, message="OpenCV 분석 준비 중")

        def on_progress(progress: int, message: str) -> None:
            _update_job(job_id, progress=progress, message=message)

        result = extract_scene_frames(
            source_path,
            frames_dir,
            sensitivity=sensitivity,
            analysis_mode=analysis_mode,
            progress_callback=on_progress,
        )
        scenes = [
            {
                **scene,
                "imageUrl": f"/media/jobs/{job_id}/frames/{scene['filename']}",
            }
            for scene in result["scenes"]
        ]
        payload = {
            "jobId": job_id,
            "sourceFilename": source_filename,
            "sourceUrl": f"/media/jobs/{job_id}/{source_path.name}",
            **{key: value for key, value in result.items() if key != "scenes"},
            "scenes": scenes,
        }
        _update_job(
            job_id,
            status="completed",
            progress=100,
            message="장면 추출 완료",
            result=payload,
        )
    except Exception as exc:
        _update_job(
            job_id,
            status="failed",
            progress=100,
            message=f"장면 추출 실패: {exc}",
            error=str(exc),
        )


def _set_job(job_id: str, value: dict[str, Any]) -> None:
    with JOBS_LOCK:
        JOBS[job_id] = value


def _update_job(job_id: str, **updates: Any) -> None:
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id].update(updates)


def _get_job(job_id: str) -> dict[str, Any] | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return dict(job) if job else None
