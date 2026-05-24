from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .scene_extractor import extract_scene_frames


ROOT_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = ROOT_DIR / "storage"
JOBS_DIR = STORAGE_DIR / "jobs"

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

        result = extract_scene_frames(
            source_path,
            frames_dir,
            sensitivity=sensitivity,
            analysis_mode=analysis_mode,
        )
    except ValueError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"장면 추출 실패: {exc}") from exc
    finally:
        await video.close()

    scenes = [
        {
            **scene,
            "imageUrl": f"/media/jobs/{job_id}/frames/{scene['filename']}",
        }
        for scene in result["scenes"]
    ]

    return {
        "jobId": job_id,
        "sourceFilename": video.filename,
        "sourceUrl": f"/media/jobs/{job_id}/{source_path.name}",
        **{key: value for key, value in result.items() if key != "scenes"},
        "scenes": scenes,
    }
