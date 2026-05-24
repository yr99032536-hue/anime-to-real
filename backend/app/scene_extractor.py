from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np


@dataclass(frozen=True)
class SceneFrame:
    id: str
    label: str
    time: float
    image_path: Path
    score: float


def extract_scene_frames(
    video_path: Path,
    output_dir: Path,
    *,
    sensitivity: int = 28,
    sample_interval: float = 2.0,
    max_frames: int = 120,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)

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
        threshold = _sensitivity_to_threshold(sensitivity)
        min_gap = max(1.0, sample_interval * 1.15)

        frames: list[SceneFrame] = []
        previous_signature: np.ndarray | None = None
        previous_time = 0.0
        last_cut_time = -999.0
        sample_count = max(1, int(duration / sample_interval) + 1) if duration else 1

        for sample_index in range(sample_count):
            time_seconds = sample_index * sample_interval
            if duration:
                time_seconds = min(time_seconds, max(duration - 0.05, 0))

            frame = _read_frame_at(capture, time_seconds)
            if frame is None:
                continue

            signature = _frame_signature(frame)
            score = _signature_distance(previous_signature, signature)
            is_first = not frames
            far_enough = time_seconds - last_cut_time >= min_gap

            if is_first or (score >= threshold and far_enough):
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
            previous_time = time_seconds

            if len(frames) >= max_frames:
                break

        if not frames:
            capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = capture.read()
            if ok:
                frames.append(
                    _write_scene_frame(frame, output_dir, index=0, time_seconds=0, score=0)
                )

        return {
            "duration": duration,
            "fps": fps,
            "frameCount": frame_count,
            "width": width,
            "height": height,
            "sampleInterval": sample_interval,
            "sensitivity": sensitivity,
            "threshold": threshold,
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
