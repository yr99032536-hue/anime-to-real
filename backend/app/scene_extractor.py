from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np


@dataclass(frozen=True)
class SceneFrame:
    id: str
    label: str
    time: float
    image_path: Path
    score: float


@dataclass(frozen=True)
class AnalysisSettings:
    mode: str
    sample_interval: float
    sensitivity: int
    threshold: float
    min_gap: float


def extract_scene_frames(
    video_path: Path,
    output_dir: Path,
    *,
    sensitivity: int = 28,
    analysis_mode: str = "adaptive",
    max_frames: int = 120,
    progress_callback: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    _notify(progress_callback, 12, "영상 메타데이터 읽는 중")

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
      raise ValueError("영상 파일을 열 수 없습니다.")

    try:
        fps = capture.get(cv2.CAP_PROP_FPS) or 0
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = frame_count / fps if fps > 0 and frame_count > 0 else 0
        if duration <= 0:
            duration = _probe_duration_by_seek(capture)

        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        _notify(progress_callback, 18, "분석 설정 계산 중")
        settings = _resolve_analysis_settings(
            capture,
            duration=duration,
            fps=fps,
            sensitivity=sensitivity,
            analysis_mode=analysis_mode,
        )

        frames: list[SceneFrame] = []
        previous_signature: np.ndarray | None = None
        last_cut_time = -999.0
        sample_count = max(1, int(duration / settings.sample_interval) + 1) if duration else 1
        _notify(progress_callback, 24, "OpenCV 장면 변화 분석 중")

        for sample_index in range(sample_count):
            time_seconds = sample_index * settings.sample_interval
            if duration:
                time_seconds = min(time_seconds, max(duration - 0.05, 0))

            frame = _read_frame_at(capture, time_seconds)
            if frame is None:
                continue

            signature = _frame_signature(frame)
            score = _signature_distance(previous_signature, signature)
            is_first = not frames
            far_enough = time_seconds - last_cut_time >= settings.min_gap

            if is_first or (score >= settings.threshold and far_enough):
                scene = _write_scene_frame(
                    frame,
                    output_dir,
                    index=len(frames),
                    time_seconds=time_seconds,
                    score=score,
                )
                frames.append(scene)
                last_cut_time = time_seconds

            previous_signature = signature

            if len(frames) >= max_frames:
                break

            if sample_index % 3 == 0 or sample_index == sample_count - 1:
                progress = 24 + int((sample_index + 1) / sample_count * 66)
                _notify(progress_callback, min(progress, 90), "OpenCV 장면 변화 분석 중")

        if not frames:
            capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = capture.read()
            if ok:
                frames.append(
                    _write_scene_frame(frame, output_dir, index=0, time_seconds=0, score=0)
                )

        _notify(progress_callback, 96, "프레임 목록 정리 중")

        return {
            "duration": duration,
            "fps": fps,
            "frameCount": frame_count,
            "width": width,
            "height": height,
            "analysisMode": settings.mode,
            "sampleInterval": settings.sample_interval,
            "sensitivity": settings.sensitivity,
            "threshold": settings.threshold,
            "minGap": settings.min_gap,
            "scenes": [
                {
                    "id": frame.id,
                    "label": frame.label,
                    "time": round(frame.time, 3),
                    "score": round(frame.score, 4),
                    "filename": frame.image_path.name,
                }
                for frame in frames
            ],
        }
    finally:
        capture.release()


def _notify(
    progress_callback: Callable[[int, str], None] | None,
    progress: int,
    message: str,
) -> None:
    if progress_callback:
        progress_callback(progress, message)


def _resolve_analysis_settings(
    capture: cv2.VideoCapture,
    *,
    duration: float,
    fps: float,
    sensitivity: int,
    analysis_mode: str,
) -> AnalysisSettings:
    if analysis_mode == "fps24":
        resolved_sensitivity = max(sensitivity, 34)
        return AnalysisSettings(
            mode="fps24",
            sample_interval=0.5,
            sensitivity=resolved_sensitivity,
            threshold=_sensitivity_to_threshold(resolved_sensitivity),
            min_gap=0.75,
        )

    adaptive_interval, adaptive_sensitivity = _adaptive_parameters(
        capture,
        duration=duration,
        fps=fps,
        base_sensitivity=sensitivity,
    )
    return AnalysisSettings(
        mode="adaptive",
        sample_interval=adaptive_interval,
        sensitivity=adaptive_sensitivity,
        threshold=_sensitivity_to_threshold(adaptive_sensitivity),
        min_gap=max(0.65, adaptive_interval * 1.5),
    )


def _adaptive_parameters(
    capture: cv2.VideoCapture,
    *,
    duration: float,
    fps: float,
    base_sensitivity: int,
) -> tuple[float, int]:
    if duration <= 0:
        return 0.75, base_sensitivity

    if duration <= 180:
        interval = 0.35
    elif duration <= 900:
        interval = 0.5
    elif duration <= 2400:
        interval = 0.75
    else:
        interval = 1.0

    if fps >= 50:
        interval = min(1.0, interval * 1.25)
    elif 20 <= fps <= 30:
        interval = max(0.35, interval * 0.9)

    motion_score = _estimate_motion_score(capture, duration=duration)
    sensitivity = base_sensitivity
    if motion_score >= 0.32:
        sensitivity -= 6
        interval = min(1.0, interval * 1.2)
    elif motion_score <= 0.12:
        sensitivity += 5
        interval = max(0.35, interval * 0.85)

    return round(interval, 2), min(48, max(8, sensitivity))


def _estimate_motion_score(capture: cv2.VideoCapture, *, duration: float) -> float:
    probe_points = min(18, max(4, int(duration // 60) + 4))
    previous_signature: np.ndarray | None = None
    distances: list[float] = []

    for index in range(probe_points):
        time_seconds = (duration * index) / max(1, probe_points - 1)
        frame = _read_frame_at(capture, min(time_seconds, max(duration - 0.05, 0)))
        if frame is None:
            continue
        signature = _frame_signature(frame)
        if previous_signature is not None:
            distances.append(_signature_distance(previous_signature, signature))
        previous_signature = signature

    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
    if not distances:
        return 0
    return float(np.median(np.array(distances, dtype=np.float32)))


def _probe_duration_by_seek(capture: cv2.VideoCapture) -> float:
    capture.set(cv2.CAP_PROP_POS_AVI_RATIO, 1)
    milliseconds = capture.get(cv2.CAP_PROP_POS_MSEC)
    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
    return milliseconds / 1000 if milliseconds else 0


def _sensitivity_to_threshold(sensitivity: int) -> float:
    clamped = min(48, max(8, sensitivity))
    ratio = (clamped - 8) / 40
    return 0.44 - ratio * 0.26


def _read_frame_at(capture: cv2.VideoCapture, time_seconds: float) -> np.ndarray | None:
    capture.set(cv2.CAP_PROP_POS_MSEC, max(0, time_seconds * 1000))
    ok, frame = capture.read()
    if not ok:
        return None
    return frame


def _frame_signature(frame: np.ndarray) -> np.ndarray:
    resized = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    hist_hs = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
    hist_gray = cv2.calcHist([gray], [0], None, [32], [0, 256])
    cv2.normalize(hist_hs, hist_hs)
    cv2.normalize(hist_gray, hist_gray)

    edges = cv2.Canny(gray, 60, 140)
    edge_density = np.array([float(np.mean(edges > 0))], dtype=np.float32)

    return np.concatenate(
        [hist_hs.flatten(), hist_gray.flatten(), edge_density]
    ).astype(np.float32)


def _signature_distance(previous: np.ndarray | None, current: np.ndarray) -> float:
    if previous is None:
        return 1.0
    return float(cv2.compareHist(previous, current, cv2.HISTCMP_BHATTACHARYYA))


def _write_scene_frame(
    frame: np.ndarray,
    output_dir: Path,
    *,
    index: int,
    time_seconds: float,
    score: float,
) -> SceneFrame:
    label = f"Scene {index + 1}"
    frame_id = f"scene-{index + 1:03d}"
    filename = f"{frame_id}-{int(time_seconds * 1000):010d}.jpg"
    output_path = output_dir / filename

    preview = _fit_preview(frame, width=960)
    ok, encoded = cv2.imencode(".jpg", preview, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise ValueError("프레임 이미지를 JPEG로 인코딩하지 못했습니다.")
    output_path.write_bytes(encoded.tobytes())

    return SceneFrame(
        id=frame_id,
        label=label,
        time=time_seconds,
        image_path=output_path,
        score=score,
    )


def _fit_preview(frame: np.ndarray, *, width: int) -> np.ndarray:
    height, original_width = frame.shape[:2]
    if original_width <= width:
        return frame
    ratio = width / original_width
    return cv2.resize(
        frame,
        (width, int(height * ratio)),
        interpolation=cv2.INTER_AREA,
    )
