"""
YOLO object detector for basketball analysis.
Keeps the original model-based player/ball detection and adds a lightweight
rule-based basketball candidate compensation path for small-ball miss cases.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """Single-frame detection result."""

    bbox: Tuple[float, float, float, float]
    confidence: float
    class_id: int
    class_name: str
    frame_index: int = 0
    timestamp: float = 0.0
    source: str = "model"
    metadata: Optional[Dict[str, Any]] = None

    def get_center(self) -> Tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def get_area(self) -> float:
        x1, y1, x2, y2 = self.bbox
        return max(0.0, (x2 - x1) * (y2 - y1))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "bbox": self.bbox,
            "confidence": self.confidence,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "center": self.get_center(),
            "area": self.get_area(),
            "frame_index": self.frame_index,
            "timestamp": self.timestamp,
            "source": self.source,
            "metadata": self.metadata or {},
        }


class YOLODetector:
    """YOLO detector with optional rule-based basketball candidate compensation."""

    CLASS_NAMES = {
        0: "person",
        32: "sports ball",
    }
    TARGET_CLASS_IDS = [0, 32]

    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        device: str = "cpu",
        enable_ball_candidate_compensation: bool = True,
    ):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.device = device
        self.enable_ball_candidate_compensation = enable_ball_candidate_compensation
        self.model = None
        self.previous_frame: Optional[np.ndarray] = None
        self.ball_candidate_min_confidence = 0.18
        self.ball_candidate_merge_distance = 28.0
        self.max_ball_candidate_size = 48

    def load_model(self):
        try:
            from ultralytics import YOLO

            logger.info("Loading YOLO model: %s", self.model_path)
            self.model = YOLO(self.model_path)

            if hasattr(self.model, "names"):
                available_classes = set(self.model.names.values())
                required_classes = set(self.CLASS_NAMES.values())
                missing_classes = required_classes - available_classes
                if missing_classes:
                    logger.warning("YOLO model is missing classes: %s", missing_classes)

            logger.info("YOLO model loaded successfully")
            return True
        except ImportError:
            logger.error("Ultralytics is not installed. Run: pip install ultralytics")
            return False
        except Exception as exc:
            logger.error("Failed to load YOLO model: %s", exc)
            return False

    def detect(
        self,
        frame: np.ndarray,
        frame_index: int = 0,
        timestamp: float = 0.0,
    ) -> List[Detection]:
        if self.model is None and not self.load_model():
            return []

        try:
            results = self.model(frame, verbose=False, device=self.device)
            detections: List[Detection] = []

            for result in results:
                if result.boxes is None:
                    continue

                for box in result.boxes:
                    confidence = float(box.conf.item())
                    class_id = int(box.cls.item())

                    if class_id not in self.TARGET_CLASS_IDS:
                        continue
                    if confidence < self.confidence_threshold:
                        continue

                    bbox = tuple(box.xyxy[0].tolist())
                    detections.append(
                        Detection(
                            bbox=bbox,
                            confidence=confidence,
                            class_id=class_id,
                            class_name=self.CLASS_NAMES.get(class_id, f"class_{class_id}"),
                            frame_index=frame_index,
                            timestamp=timestamp,
                            source="model",
                            metadata={},
                        )
                    )

            if self.enable_ball_candidate_compensation:
                players, model_balls = self.separate_players_and_balls(detections)
                detections.extend(
                    self._detect_ball_candidates(
                        frame=frame,
                        players=players,
                        model_balls=model_balls,
                        frame_index=frame_index,
                        timestamp=timestamp,
                    )
                )

            self.previous_frame = frame.copy()
            logger.debug("frame %s: detected %s targets", frame_index, len(detections))
            return detections
        except Exception as exc:
            logger.error("Detection failed: %s", exc)
            return []

    def detect_batch(
        self,
        frames: List[np.ndarray],
        start_frame: int = 0,
        fps: float = 30.0,
        frame_indices: Optional[List[int]] = None,
    ) -> Dict[int, List[Detection]]:
        if self.model is None and not self.load_model():
            return {}

        all_detections: Dict[int, List[Detection]] = {}
        for i, frame in enumerate(frames):
            frame_index = (
                frame_indices[i]
                if isinstance(frame_indices, list) and i < len(frame_indices)
                else start_frame + i
            )
            timestamp = frame_index / fps if fps > 0 else 0.0
            detections = self.detect(frame, frame_index, timestamp)
            all_detections[frame_index] = detections
        return all_detections

    def filter_detections(
        self,
        detections: List[Detection],
        min_size: int = 20,
        max_size: int = 1000,
    ) -> List[Detection]:
        filtered: List[Detection] = []
        for detection in detections:
            width = detection.bbox[2] - detection.bbox[0]
            height = detection.bbox[3] - detection.bbox[1]

            if detection.class_id == 32:
                if width < 6 or height < 6:
                    continue
                if width > max(80, self.max_ball_candidate_size) or height > max(80, self.max_ball_candidate_size):
                    continue
                if detection.source == "rule" and detection.confidence < self.ball_candidate_min_confidence:
                    continue
            else:
                if width < min_size or height < min_size:
                    continue
                if width > max_size or height > max_size:
                    continue

            filtered.append(detection)

        logger.debug("filtered %s/%s detections", len(filtered), len(detections))
        return filtered

    def separate_players_and_balls(
        self, detections: List[Detection]
    ) -> Tuple[List[Detection], List[Detection]]:
        players = [d for d in detections if d.class_id == 0]
        balls = [d for d in detections if d.class_id == 32]
        return players, balls

    def draw_detections(
        self, frame: np.ndarray, detections: List[Detection], show_labels: bool = True
    ) -> np.ndarray:
        result_frame = frame.copy()
        player_color = (0, 255, 0)
        ball_color = (0, 0, 255)
        rule_ball_color = (0, 165, 255)

        for detection in detections:
            if detection.class_id == 0:
                color = player_color
            elif detection.source == "rule":
                color = rule_ball_color
            else:
                color = ball_color

            x1, y1, x2, y2 = map(int, detection.bbox)
            cv2.rectangle(result_frame, (x1, y1), (x2, y2), color, 2)

            if show_labels:
                label = f"{detection.class_name} {detection.confidence:.2f}"
                if detection.class_id == 32 and detection.source == "rule":
                    label = f"ball(rule) {detection.confidence:.2f}"
                (label_width, label_height), baseline = cv2.getTextSize(
                    label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
                )
                cv2.rectangle(
                    result_frame,
                    (x1, y1 - label_height - baseline - 2),
                    (x1 + label_width, y1),
                    color,
                    -1,
                )
                cv2.putText(
                    result_frame,
                    label,
                    (x1, y1 - baseline - 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1,
                )

        return result_frame

    def get_detection_statistics(self, all_detections: Dict[int, List[Detection]]) -> Dict[str, Any]:
        total_frames = len(all_detections)
        total_detections = 0
        player_detections = 0
        ball_detections = 0
        model_ball_detections = 0
        rule_ball_detections = 0
        candidate_confidences: List[float] = []

        for frame_detections in all_detections.values():
            total_detections += len(frame_detections)
            for detection in frame_detections:
                if detection.class_id == 0:
                    player_detections += 1
                elif detection.class_id == 32:
                    ball_detections += 1
                    if detection.source == "rule":
                        rule_ball_detections += 1
                    else:
                        model_ball_detections += 1
                    candidate_confidences.append(float(detection.confidence))

        return {
            "total_frames": total_frames,
            "total_detections": total_detections,
            "player_detections": player_detections,
            "ball_detections": ball_detections,
            "model_ball_detections": model_ball_detections,
            "rule_ball_detections": rule_ball_detections,
            "average_ball_confidence": round(sum(candidate_confidences) / len(candidate_confidences), 4)
            if candidate_confidences
            else 0.0,
            "avg_detections_per_frame": total_detections / total_frames if total_frames > 0 else 0.0,
            "avg_players_per_frame": player_detections / total_frames if total_frames > 0 else 0.0,
            "avg_balls_per_frame": ball_detections / total_frames if total_frames > 0 else 0.0,
        }

    def _detect_ball_candidates(
        self,
        frame: np.ndarray,
        players: List[Detection],
        model_balls: List[Detection],
        frame_index: int,
        timestamp: float,
    ) -> List[Detection]:
        if frame is None or not players:
            return []

        frame_height, frame_width = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        current_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        previous_gray = None
        if self.previous_frame is not None and self.previous_frame.shape[:2] == frame.shape[:2]:
            previous_gray = cv2.cvtColor(self.previous_frame, cv2.COLOR_BGR2GRAY)

        candidates: List[Detection] = []
        for player in players:
            x1, y1, x2, y2 = [int(value) for value in player.bbox]
            width = max(1, x2 - x1)
            height = max(1, y2 - y1)

            search_left = max(0, x1 - int(width * 0.35))
            search_right = min(frame_width, x2 + int(width * 0.35))
            search_top = max(0, y1 + int(height * 0.08))
            search_bottom = min(frame_height, y1 + int(height * 0.72))
            if search_right - search_left < 8 or search_bottom - search_top < 8:
                continue

            roi_hsv = hsv[search_top:search_bottom, search_left:search_right]
            color_mask = self._build_ball_color_mask(roi_hsv)
            combined_mask = color_mask

            if previous_gray is not None:
                roi_prev = previous_gray[search_top:search_bottom, search_left:search_right]
                roi_curr = current_gray[search_top:search_bottom, search_left:search_right]
                motion_mask = cv2.absdiff(roi_curr, roi_prev)
                _, motion_mask = cv2.threshold(motion_mask, 18, 255, cv2.THRESH_BINARY)
                combined_mask = cv2.bitwise_and(color_mask, motion_mask)

            kernel = np.ones((3, 3), np.uint8)
            combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel)
            combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel)
            contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for contour in contours:
                area = cv2.contourArea(contour)
                if area < 20 or area > 1200:
                    continue

                bx, by, bw, bh = cv2.boundingRect(contour)
                if bw < 6 or bh < 6 or bw > self.max_ball_candidate_size or bh > self.max_ball_candidate_size:
                    continue

                aspect_ratio = bw / max(bh, 1)
                if aspect_ratio < 0.55 or aspect_ratio > 1.65:
                    continue

                candidate_bbox = (
                    float(search_left + bx),
                    float(search_top + by),
                    float(search_left + bx + bw),
                    float(search_top + by + bh),
                )
                candidate_center = (
                    (candidate_bbox[0] + candidate_bbox[2]) / 2,
                    (candidate_bbox[1] + candidate_bbox[3]) / 2,
                )
                if self._is_near_existing_ball(candidate_center, model_balls):
                    continue

                player_center = player.get_center()
                distance_to_player = np.linalg.norm(np.array(candidate_center) - np.array(player_center))
                normalized_distance = min(1.0, distance_to_player / max(width * 0.9, 1))
                color_score = min(1.0, area / 180.0)
                motion_score = 0.35 if previous_gray is not None else 0.15
                confidence = 0.2 + color_score * 0.35 + motion_score + (1.0 - normalized_distance) * 0.2
                confidence = max(self.ball_candidate_min_confidence, min(round(confidence, 4), 0.68))

                candidates.append(
                    Detection(
                        bbox=candidate_bbox,
                        confidence=confidence,
                        class_id=32,
                        class_name="sports ball",
                        frame_index=frame_index,
                        timestamp=timestamp,
                        source="rule",
                        metadata={
                            "ball_candidate_confidence": confidence,
                            "anchor_player_frame": player.frame_index,
                            "motion_supported": previous_gray is not None,
                            "color_supported": True,
                        },
                    )
                )

        return self._deduplicate_ball_candidates(candidates)

    def _build_ball_color_mask(self, hsv_roi: np.ndarray) -> np.ndarray:
        orange_low = np.array([5, 80, 60], dtype=np.uint8)
        orange_high = np.array([25, 255, 255], dtype=np.uint8)
        brown_low = np.array([0, 50, 40], dtype=np.uint8)
        brown_high = np.array([18, 200, 200], dtype=np.uint8)
        orange_mask = cv2.inRange(hsv_roi, orange_low, orange_high)
        brown_mask = cv2.inRange(hsv_roi, brown_low, brown_high)
        return cv2.bitwise_or(orange_mask, brown_mask)

    def _is_near_existing_ball(
        self, center: Tuple[float, float], model_balls: List[Detection]
    ) -> bool:
        for ball in model_balls:
            if np.linalg.norm(np.array(center) - np.array(ball.get_center())) <= self.ball_candidate_merge_distance:
                return True
        return False

    def _deduplicate_ball_candidates(self, candidates: List[Detection]) -> List[Detection]:
        if not candidates:
            return []

        deduplicated: List[Detection] = []
        for candidate in sorted(candidates, key=lambda item: item.confidence, reverse=True):
            candidate_center = candidate.get_center()
            if any(
                np.linalg.norm(np.array(candidate_center) - np.array(existing.get_center()))
                <= self.ball_candidate_merge_distance
                for existing in deduplicated
            ):
                continue
            deduplicated.append(candidate)
        return deduplicated
