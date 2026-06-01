"""
model.py
YOLO model loader and inference for dice detection.
Loaded once at server startup and kept in memory.
"""

import os
import time
os.environ["YOLO_TELEMETRY"] = "False"
os.environ["ULTRALYTICS_TELEMETRY"] = "0"

import cv2
import numpy as np
from pathlib import Path

# Model is loaded lazily on first use and cached
_model = None
MODEL_PATH = Path(__file__).parent.parent / "model" / "best.pt"

# Maps YOLO class names to (die_size, value) tuples
# e.g. "d10x8" -> (10, 8), "d20x18" -> (20, 18)
def _parse_class_name(class_name: str) -> tuple[int, int] | None:
    try:
        parts = class_name.split("x")
        die_size = int(parts[0].replace("d", ""))
        value = int(parts[1])
        return die_size, value
    except Exception:
        return None


def get_model():
    global _model
    if _model is None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Model not found at {MODEL_PATH}. "
                "Copy best.pt to Process/model/best.pt"
            )
        try:
            t0 = time.time()
            print("Importing YOLO...", flush=True)
            from ultralytics import YOLO
            print(f"YOLO imported in {time.time()-t0:.2f}s", flush=True)

            t1 = time.time()
            print("Loading model weights...", flush=True)
            _model = YOLO(str(MODEL_PATH), task="detect")
            print(f"Model loaded in {time.time()-t1:.2f}s", flush=True)

            t2 = time.time()
            print("Warming up model...", flush=True)
            import numpy as np
            dummy = np.zeros((640, 640, 3), dtype=np.uint8)
            _model.predict(source=dummy, device=0, verbose=False)
            print(f"Warmup complete in {time.time()-t2:.2f}s", flush=True)

            print(f"Total model init: {time.time()-t0:.2f}s", flush=True)

        except Exception as e:
            print(f"YOLO load failed: {e}", flush=True)
            import traceback
            traceback.print_exc()
            raise RuntimeError(f"Failed to load YOLO model: {e}")
    return _model

def identify_dice(frame: np.ndarray, expected: dict, conf_threshold: float = 0.5) -> dict:
    """
    Run YOLO inference on a frame and match detections to expected dice.

    Args:
        frame: OpenCV BGR image array
        expected: dict of {key: {dX, count, damage_type}} from the request
                  e.g. {"0": {"dX": 10, "count": 2, "damage_type": "Piercing"}}
        conf_threshold: minimum confidence to accept a detection

    Returns:
        dict with keys:
            detections: matched results from camera {key: {damage_type, values}}
            unmatched:  fallback random results for undetected dice
    """
    import random

    model = get_model()

    # Run inference
    results = model.predict(
        source=frame,
        conf=conf_threshold,
        verbose=False,
        device=0
    )

    # Parse detections into (die_size, value) pairs with confidence
    raw_detections = []
    if results and results[0].boxes is not None:
        for box in results[0].boxes:
            class_name = results[0].names[int(box.cls)]
            parsed = _parse_class_name(class_name)
            if parsed is None:
                continue
            die_size, value = parsed
            confidence = float(box.conf)
            raw_detections.append({
                "die_size": die_size,
                "value": value,
                "confidence": confidence
            })

    # Sort by confidence descending so we prefer high-confidence detections
    raw_detections.sort(key=lambda x: -x["confidence"])

    # Build a pool of expected individual dice
    # e.g. {"0": {dX:10, count:2}} expands to two d10 slots
    expected_slots = []
    for key, entry in expected.items():
        dx = entry["dX"]
        count = entry.get("count", 1)
        damage_type = entry.get("damage_type", "Untyped")
        for _ in range(count):
            expected_slots.append({
                "key": key,
                "dX": dx,
                "damage_type": damage_type,
                "matched": False,
                "value": None,
                "from_camera": False
            })

    # Match detections to slots greedily
    # Each detection can only match one slot, each slot can only be matched once
    used_detections = set()
    for slot in expected_slots:
        for i, det in enumerate(raw_detections):
            if i in used_detections:
                continue
            if det["die_size"] == slot["dX"]:
                slot["value"] = det["value"]
                slot["from_camera"] = True
                slot["matched"] = True
                used_detections.add(i)
                break

    # For unmatched slots, generate random fallback values
    for slot in expected_slots:
        if not slot["matched"]:
            slot["value"] = random.randint(1, slot["dX"])
            slot["from_camera"] = False

    # Regroup slots back into the original key structure
    detections = {}
    unmatched = {}

    # Group by original key
    from collections import defaultdict
    groups = defaultdict(list)
    for slot in expected_slots:
        groups[slot["key"]].append(slot)

    for key, slots in groups.items():
        damage_type = slots[0]["damage_type"]
        camera_values = [s["value"] for s in slots if s["from_camera"]]
        random_values = [s["value"] for s in slots if not s["from_camera"]]

        if camera_values:
            detections[key] = {
                "damage_type": damage_type,
                "values": camera_values
            }
        if random_values:
            unmatched[key] = {
                "damage_type": damage_type,
                "values": random_values
            }

    return {
        "success": True,
        "detections": detections,
        "unmatched": unmatched
    }

def annotate_frame(frame: np.ndarray, results) -> np.ndarray:
    """
    Draw bounding boxes and class labels on a frame.
    Returns annotated copy of the frame.
    """
    annotated = frame.copy()

    CLASS_COLORS = {
        "d4":  (0,   255, 100),
        "d6":  (0,   180, 255),
        "d8":  (255, 180, 0  ),
        "d10": (255, 100, 0  ),
        "d12": (180, 0,   255),
        "d20": (0,   100, 255),
        "d100":(255, 0,   180),
    }

    if results and results[0].boxes is not None:
        for box in results[0].boxes:
            class_name = results[0].names[int(box.cls)]
            confidence = float(box.conf)
            parsed = _parse_class_name(class_name)
            if parsed is None:
                continue

            die_size, value = parsed
            color = CLASS_COLORS.get(f"d{die_size}", (200, 200, 200))

            x1, y1, x2, y2 = map(int, box.xyxy[0])

            # Bounding box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

            # Label
            label = f"d{die_size} → {value}  {confidence:.2f}"
            (lw, lh), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
            )
            cv2.rectangle(
                annotated,
                (x1, y1 - lh - baseline - 6),
                (x1 + lw + 4, y1),
                color, -1
            )
            cv2.putText(
                annotated, label,
                (x1 + 2, y1 - baseline - 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6, (0, 0, 0), 2
            )

    return annotated


def identify_dice_with_annotation(
    frame: np.ndarray,
    expected: dict,
    conf_threshold: float = 0.5
) -> tuple[dict, np.ndarray]:
    import random
    from collections import defaultdict

    model = get_model()

    results = model.predict(
        source=frame,
        conf=conf_threshold,
        verbose=False,
        device=0
    )

    # Annotate full frame first
    annotated = annotate_frame(frame, results)

    # Collect all bounding boxes for cropping
    all_boxes = []
    raw_detections = []

    if results and results[0].boxes is not None:
        for box in results[0].boxes:
            class_name = results[0].names[int(box.cls)]
            parsed = _parse_class_name(class_name)
            if parsed is None:
                continue
            die_size, value = parsed
            confidence = float(box.conf)
            raw_detections.append({
                "die_size": die_size,
                "value": value,
                "confidence": confidence
            })
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            all_boxes.append((x1, y1, x2, y2))

    # Crop annotated frame to region containing all detected dice
    if all_boxes:
        annotated = crop_to_detections(annotated, all_boxes, padding=40)

    raw_detections.sort(key=lambda x: -x["confidence"])

    # --- matching logic unchanged from before ---
    expected_slots = []
    for key, entry in expected.items():
        dx = entry["dX"]
        count = entry.get("count", 1)
        damage_type = entry.get("damage_type", "Untyped")
        for _ in range(count):
            expected_slots.append({
                "key": key,
                "dX": dx,
                "damage_type": damage_type,
                "matched": False,
                "value": None,
                "from_camera": False
            })

    used_detections = set()
    for slot in expected_slots:
        for i, det in enumerate(raw_detections):
            if i in used_detections:
                continue
            if det["die_size"] == slot["dX"]:
                slot["value"] = det["value"]
                slot["from_camera"] = True
                slot["matched"] = True
                used_detections.add(i)
                break

    for slot in expected_slots:
        if not slot["matched"]:
            slot["value"] = random.randint(1, slot["dX"])
            slot["from_camera"] = False

    groups = defaultdict(list)
    for slot in expected_slots:
        groups[slot["key"]].append(slot)

    detections = {}
    unmatched = {}

    for key, slots in groups.items():
        damage_type = slots[0]["damage_type"]
        camera_values = [s["value"] for s in slots if s["from_camera"]]
        random_values = [s["value"] for s in slots if not s["from_camera"]]

        if camera_values:
            detections[key] = {
                "damage_type": damage_type,
                "values": camera_values
            }
        if random_values:
            unmatched[key] = {
                "damage_type": damage_type,
                "values": random_values
            }

    return {
        "success": True,
        "detections": detections,
        "unmatched": unmatched
    }, annotated


def crop_to_detections(
    frame: np.ndarray,
    boxes: list[tuple[int, int, int, int]],
    padding: int = 40
) -> np.ndarray:
    """
    Crop frame to the union of all bounding boxes with padding.
    If no boxes or crop would be too small, returns the original frame.

    Args:
        frame: annotated BGR image
        boxes: list of (x1, y1, x2, y2) bounding boxes
        padding: pixels to add around the cropped region
    
    Returns:
        Cropped frame or original if crop not useful
    """
    if not boxes:
        return frame

    h, w = frame.shape[:2]

    # Find union of all boxes
    min_x = min(b[0] for b in boxes)
    min_y = min(b[1] for b in boxes)
    max_x = max(b[2] for b in boxes)
    max_y = max(b[3] for b in boxes)

    # Add padding, clamped to frame bounds
    x1 = max(0, min_x - padding)
    y1 = max(0, min_y - padding)
    x2 = min(w, max_x + padding)
    y2 = min(h, max_y + padding)

    # Only crop if the region is meaningfully smaller than the full frame
    crop_area = (x2 - x1) * (y2 - y1)
    full_area = w * h
    if crop_area > full_area * 0.75:
        # Cropped region is more than 75% of frame — not worth cropping
        return frame

    cropped = frame[y1:y2, x1:x2]
    return cropped