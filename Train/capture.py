"""
capture.py
Dataset capture tool for Real Dice Foundry.

Usage:
    python capture.py --class d6x4

Controls:
    SPACE  - capture image and save to the class folder
    Q      - quit
    R      - show current class and image count
"""

import cv2
import argparse
import os
from pathlib import Path
from datetime import datetime

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

CAMERA_INDEX = 1          # update to match your phone camera index
RAW_DIR = Path("Images/Raw")

VALID_CLASSES = [
    "d4x1", "d4x2", "d4x3", "d4x4",
    "d6x1", "d6x2", "d6x3", "d6x4", "d6x5", "d6x6",
    "d8x1", "d8x2", "d8x3", "d8x4", "d8x5", "d8x6", "d8x7", "d8x8",
    "d10x1", "d10x2", "d10x3", "d10x4", "d10x5",
    "d10x6", "d10x7", "d10x8", "d10x9", "d10x10",
    "d100x00", "d100x10", "d100x20", "d100x30", "d100x40",
    "d100x50", "d100x60", "d100x70", "d100x80", "d100x90",
    "d12x1", "d12x2", "d12x3", "d12x4", "d12x5", "d12x6",
    "d12x7", "d12x8", "d12x9", "d12x10", "d12x11", "d12x12",
    "d20x1", "d20x2", "d20x3", "d20x4", "d20x5",
    "d20x6", "d20x7", "d20x8", "d20x9", "d20x10",
    "d20x11", "d20x12", "d20x13", "d20x14", "d20x15",
    "d20x16", "d20x17", "d20x18", "d20x19", "d20x20",
]

# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def get_next_filename(class_dir: Path) -> Path:
    """Generate a timestamped filename for the next capture."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return class_dir / f"{timestamp}.jpg"


def count_images(class_dir: Path) -> int:
    """Count existing images in a class folder."""
    if not class_dir.exists():
        return 0
    return len([f for f in class_dir.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")])


def draw_overlay(frame, class_name: str, image_count: int, last_saved: str | None):
    """Draw HUD overlay on the camera frame."""
    h, w = frame.shape[:2]

    # Semi-transparent dark bar at top
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 70), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

    # Class name
    cv2.putText(
        frame,
        f"Class: {class_name}",
        (10, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 100),
        2
    )

    # Image count
    cv2.putText(
        frame,
        f"Captured: {image_count}",
        (10, 55),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (200, 200, 200),
        2
    )

    # Controls hint at bottom
    cv2.rectangle(frame, (0, h - 35), (w, h), (0, 0, 0), -1)
    cv2.putText(
        frame,
        "SPACE: capture   Q: quit",
        (10, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (180, 180, 180),
        1
    )

    # Flash "SAVED" when an image was just captured
    if last_saved:
        cv2.putText(
            frame,
            f"SAVED: {last_saved}",
            (w - 320, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2
        )

    return frame


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Dice dataset capture tool")
    parser.add_argument(
        "--class", 
        dest="dice_class",
        required=True,
        help=f"Dice class to capture. Valid options: {', '.join(VALID_CLASSES)}"
    )
    parser.add_argument(
        "--camera",
        type=int,
        default=CAMERA_INDEX,
        help=f"Camera index (default: {CAMERA_INDEX})"
    )
    args = parser.parse_args()

    # Validate class
    if args.dice_class not in VALID_CLASSES:
        print(f"Error: '{args.dice_class}' is not a valid class.")
        print(f"Valid classes: {', '.join(VALID_CLASSES)}")
        return

    # Set up output directory
    class_dir = RAW_DIR / args.dice_class
    class_dir.mkdir(parents=True, exist_ok=True)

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
        print(f"Error: Could not open camera {args.camera}")
        return

    print(f"Capturing class: {args.dice_class}")
    print(f"Saving to: {class_dir.resolve()}")
    print(f"Existing images: {count_images(class_dir)}")
    print("Press SPACE to capture, Q to quit")

    image_count = count_images(class_dir)
    last_saved = None
    last_saved_timer = 0

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            print("Warning: failed to read frame")
            continue

        # Clear the "SAVED" flash after 30 frames (~1 second)
        if last_saved_timer > 0:
            last_saved_timer -= 1
            if last_saved_timer == 0:
                last_saved = None

        # Draw overlay
        display = draw_overlay(frame.copy(), args.dice_class, image_count, last_saved)
        cv2.imshow("Real Dice Foundry — Capture", display)

        key = cv2.waitKey(1) & 0xFF

        if key == ord('q') or key == ord('Q'):
            break

        elif key == ord(' '):
            # Save the raw frame (not the overlay version)
            filepath = get_next_filename(class_dir)
            cv2.imwrite(str(filepath), frame)
            image_count += 1
            last_saved = filepath.name
            last_saved_timer = 45
            print(f"Saved: {filepath.name} ({image_count} total)")

    cap.release()
    cv2.destroyAllWindows()
    print(f"\nSession complete. Total images for {args.dice_class}: {image_count}")


if __name__ == "__main__":
    main()