"""
live_predict.py
Live camera inference using the trained YOLOv8 dice model.
Shows the camera feed with bounding boxes and class labels overlaid.

Usage:
    python live_predict.py
    python live_predict.py --model path/to/best.pt
    python live_predict.py --camera 2 --conf 0.5
"""

import cv2
import argparse
import time
from pathlib import Path
from ultralytics import YOLO

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

DEFAULT_MODEL  = "runs/detect/runs/d4-6-10-20_v17/weights/best.pt"
DEFAULT_CAMERA = 1
DEFAULT_CONF   = 0.5    # minimum confidence to display a detection
INFERENCE_SIZE = 640    # must match training image size

# Class label display names — maps model class to friendly label
CLASS_DISPLAY = {
    "d4x1": "d4 -> 1",
    "d4x2": "d4 -> 2",
    "d4x3": "d4 -> 3",
    "d4x4": "d4 -> 4",
    "d6x1": "d6 -> 1",
    "d6x2": "d6 -> 2",
    "d6x3": "d6 -> 3",
    "d6x4": "d6 -> 4",
    "d6x5": "d6 -> 5",
    "d6x6": "d6 -> 6",
    "d10x1": "d10 -> 1", #maybe 50 per d10 face
    "d10x2": "d10 -> 2",
    "d10x3": "d10 -> 3",
    "d10x4": "d10 -> 4",
    "d10x5": "d10 -> 5", 
    "d10x6": "d10 -> 6",
    "d10x7": "d10 -> 7",
    "d10x8": "d10 -> 8", 
    "d10x9": "d10 -> 9",
    "d10x10": "d10 -> 10",  
    "d20x1": "d20 -> 1", 
    "d20x2": "d20 -> 2", 
    "d20x3": "d20 -> 3",
    "d20x4": "d20 -> 4",
    "d20x5": "d20 -> 5",
    "d20x6": "d20 -> 6",
    "d20x7": "d20 -> 7",
    "d20x8": "d20 -> 8", 
    "d20x9": "d20 -> 9", 
    "d20x10": "d20 -> 10", 
    "d20x11": "d20 -> 11",
    "d20x12": "d20 -> 12",
    "d20x13": "d20 -> 13",
    "d20x14": "d20 -> 14",
    "d20x15": "d20 -> 15",  
    "d20x16": "d20 -> 16",
    "d20x17": "d20 -> 17",
    "d20x18": "d20 -> 18",
    "d20x19": "d20 -> 19",
    "d20x20": "d20 -> 20",
    
}


# Color per class (BGR)
CLASS_COLORS = {
    "d4x1": (255,  0,0),
    "d4x2": (200,   0,0),
    "d4x3": (150, 0,0),
    "d4x4": (100, 0,0),

    "d6x1": (0,255,0),
    "d6x2": (0,225,0),
    "d6x3": (0,295,0),
    "d6x4": (0,165,0),
    "d6x5": (0,135,0),
    "d6x6": (0,105,0),

    "d10x1": (255,255,0),
    "d10x2": (240,240,0),
    "d10x3": (225,225,0),
    "d10x4": (210,210,0),
    "d10x5": (195,195,0),
    "d10x6": (180,180,0),
    "d10x7": (165,165,0),
    "d10x8": (150,150,0),
    "d10x9": (135,135,0),
    "d10x10": (110,110,0),

    "d20x1": (0,255,255),
    "d20x2": (0,247,247),
    "d20x3": (0,239,239),
    "d20x4": (0,231,231),
    "d20x5": (0,224,224),
    "d20x6": (0,216,216),
    "d20x7": (0,208,208),
    "d20x8": (0,200,200),
    "d20x9": (0,193,293),
    "d20x18": (0,116,116),
    "d20x19": (0,108,108),
    "d20x20": (0,100,100),

}
DEFAULT_COLOR = (200, 200, 200)

# ─────────────────────────────────────────────
# Overlay helpers
# ─────────────────────────────────────────────

def draw_detections(frame, results, conf_threshold: float):
    """Draw bounding boxes and labels on the frame."""
    detections = []

    for result in results:
        boxes = result.boxes
        if boxes is None:
            continue

        for box in boxes:
            conf = float(box.conf)
            if conf < conf_threshold:
                continue

            class_id   = int(box.cls)
            class_name = result.names[class_id]
            display    = CLASS_DISPLAY.get(class_name, class_name)
            color      = CLASS_COLORS.get(class_name, DEFAULT_COLOR)

            # Bounding box coordinates
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            # Draw box
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

            # Label background
            label = f"{display}  {conf:.2f}"
            (lw, lh), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
            )
            cv2.rectangle(
                frame,
                (x1, y1 - lh - baseline - 6),
                (x1 + lw + 4, y1),
                color, -1
            )

            # Label text
            cv2.putText(
                frame, label,
                (x1 + 2, y1 - baseline - 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6, (0, 0, 0), 2
            )

            detections.append((class_name, conf))

    return frame, detections


def draw_hud(frame, fps: float, detections: list, conf_threshold: float):
    """Draw FPS and detection summary at the top of the frame."""
    h, w = frame.shape[:2]

    # Top bar
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 40), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

    # FPS
    cv2.putText(
        frame, f"FPS: {fps:.1f}",
        (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2
    )

    # Confidence threshold
    cv2.putText(
        frame, f"Conf: {conf_threshold:.2f}",
        (120, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2
    )

    # Detection count
    det_text = f"Detections: {len(detections)}" if detections else "No detections"
    cv2.putText(
        frame, det_text,
        (260, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
        (0, 255, 100) if detections else (100, 100, 100), 2
    )

    # Bottom controls bar
    cv2.rectangle(frame, (0, h - 35), (w, h), (0, 0, 0), -1)
    cv2.putText(
        frame,
        "Q: quit   +/-: adjust confidence",
        (10, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1
    )

    return frame


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Live dice detection")
    parser.add_argument("--model",  default=DEFAULT_MODEL,
                        help="Path to trained model weights")
    parser.add_argument("--camera", type=int, default=DEFAULT_CAMERA,
                        help=f"Camera index (default: {DEFAULT_CAMERA})")
    parser.add_argument("--conf",   type=float, default=DEFAULT_CONF,
                        help=f"Confidence threshold (default: {DEFAULT_CONF})")
    args = parser.parse_args()

    # Load model
    model_path = Path(args.model)
    if not model_path.exists():
        print(f"Error: model not found at {model_path}")
        print("Run training first with: python train.py")
        return

    print(f"Loading model from {model_path}...")
    model = YOLO(str(model_path))
    print("Model loaded.")

    # Open camera
    print(f"Opening camera {args.camera}...")
    cap = cv2.VideoCapture(args.camera, cv2.CAP_MSMF)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        cap = cv2.VideoCapture(args.camera)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    if not cap.isOpened():
        print(f"Error: could not open camera {args.camera}")
        return

    print("Running — press Q to quit, +/- to adjust confidence threshold")

    conf_threshold = args.conf
    fps = 0.0
    frame_times = []

    cv2.namedWindow("Real Dice Foundry — Live", cv2.WINDOW_NORMAL)

    while True:
        frame_start = time.perf_counter()

        ret, frame = cap.read()
        if not ret or frame is None:
            continue

        # Run inference
        results = model.predict(
            source=frame,
            imgsz=INFERENCE_SIZE,
            conf=conf_threshold,
            device=0,
            verbose=False
        )

        # Draw detections
        frame, detections = draw_detections(frame, results, conf_threshold)
        frame = draw_hud(frame, fps, detections, conf_threshold)

        cv2.imshow("Real Dice Foundry — Live", frame)

        # FPS calculation — rolling average over last 30 frames
        frame_times.append(time.perf_counter() - frame_start)
        if len(frame_times) > 30:
            frame_times.pop(0)
        fps = 1.0 / (sum(frame_times) / len(frame_times))

        # Key handling
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == ord('Q'):
            break
        elif key == ord('+') or key == ord('='):
            conf_threshold = min(0.95, conf_threshold + 0.05)
            print(f"Confidence threshold: {conf_threshold:.2f}")
        elif key == ord('-'):
            conf_threshold = max(0.05, conf_threshold - 0.05)
            print(f"Confidence threshold: {conf_threshold:.2f}")

    cap.release()
    cv2.destroyAllWindows()
    print("Done.")


if __name__ == "__main__":
    main()