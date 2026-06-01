"""
train.py
YOLOv8 training script for Real Dice Foundry.

Usage:
    # First training run
    python train.py

    # Resume interrupted training
    python train.py --resume

    # Evaluate on test set after training
    python train.py --evaluate

    # Run all: train then evaluate
    python train.py --evaluate
"""

import argparse
from pathlib import Path
from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

DATASET_YAML    = "dataset.yaml"
MODEL_SIZE      = "yolov8s"       # nano — fast to train, good for small datasets
                                  # options: yolov8n, yolov8s, yolov8m, yolov8l
EPOCHS          = 500
IMAGE_SIZE      = 640
BATCH_SIZE      = 16              # increase if GPU has headroom, decrease if OOM
PATIENCE        = 30              # stop early if no improvement after this many epochs
RUNS_DIR        = "runs"          # where YOLOv8 saves results
PROJECT_NAME    = "dice_detector"
RUN_NAME        = "d4-6-10-20_v17"

class MAP50Trainer(DetectionTrainer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        print("MAP50Trainer initialized — custom fitness active", flush=True)

    def validate(self):
        metrics, fitness = super().validate()
        map50 = metrics.get("metrics/mAP50(B)", 0)
        metrics["fitness"] = map50
        if self.best_fitness is None or map50 > self.best_fitness:
            self.best_fitness = map50
        return metrics, map50
    


# ─────────────────────────────────────────────
# Train
# ─────────────────────────────────────────────

def train(resume: bool = False):
    if resume:
        last_run = Path(RUNS_DIR) / "detect" / "runs" / RUN_NAME / "weights" / "last.pt"
        if not last_run.exists():
            print(f"No checkpoint found at {last_run} — starting fresh")
            resume = False

    if resume:
        print(f"Resuming training from {last_run}")
        model = YOLO(str(last_run))
        results = model.train(resume=True)
    else:
        print(f"Starting training with {MODEL_SIZE}")
        model = YOLO(f"{MODEL_SIZE}.pt")
        results = model.train(
            data=DATASET_YAML,
            epochs=EPOCHS,
            imgsz=IMAGE_SIZE,
            batch=BATCH_SIZE,
            patience=PATIENCE,
            project=RUNS_DIR,
            name=RUN_NAME,
            device=0,
            workers=4,
            verbose=True,
            trainer=MAP50Trainer,
            hsv_h=0.015,
            hsv_s=0.7,
            hsv_v=0.4,
            fliplr=0.5,
            flipud=0.5,
            degrees=30.0,
            scale=0.3,
            translate=0.1,
            mosaic=0.1,
            mixup=0.05,
            amp=True,
            cache=False,
        )

    return results
# ─────────────────────────────────────────────
# Evaluate
# ─────────────────────────────────────────────

def evaluate():
    best_weights = Path(RUNS_DIR) / "detect" / "runs" / RUN_NAME / "weights" / "best.pt"
    if not best_weights.exists():
        print(f"No trained model found at {best_weights}")
        print("Run training first with: python train.py")
        return

    print(f"\nEvaluating best model on test set...")
    model = YOLO(str(best_weights))

    results = model.val(
        data=DATASET_YAML,
        split="test",
        imgsz=IMAGE_SIZE,
        device=0,
        verbose=True
    )

    # Print key metrics
    print(f"\n{'─' * 40}")
    print("Test Set Results:")
    print(f"  mAP50:    {results.box.map50:.4f}")
    print(f"  mAP50-95: {results.box.map:.4f}")
    print(f"  Precision: {results.box.mp:.4f}")
    print(f"  Recall:    {results.box.mr:.4f}")
    print(f"{'─' * 40}")
    print("\nPer-class results:")
    for i, class_name in enumerate(results.names.values()):
        ap = results.box.ap50[i] if i < len(results.box.ap50) else 0
        print(f"  {class_name}: AP50={ap:.4f}")

    return results


# ─────────────────────────────────────────────
# Predict (quick visual check on test images)
# ─────────────────────────────────────────────

def predict_samples():
    best_weights = Path(RUNS_DIR) / "detect" / "runs" / RUN_NAME / "weights" / "best.pt"
    if not best_weights.exists():
        print("No trained model found — run training first")
        return

    test_images = list(Path("Images/Test/images").iterdir())#[:8]
    if not test_images:
        print("No test images found")
        return

    print(f"\nRunning predictions on {len(test_images)} sample test images...")
    #model = YOLO(str(best_weights))
    model = YOLO( Path(RUNS_DIR) / "detect" / "runs" / RUN_NAME / "weights" / "best.pt")

    results = model.predict(
        source=test_images,
        imgsz=IMAGE_SIZE,
        device=0,
        save=True,
        project=RUNS_DIR,
        name=f"{RUN_NAME}_predictions",
        conf=0.25
    )

    print(f"\nPrediction results saved to {RUNS_DIR}/{RUN_NAME}_predictions/")
    for r in results:
        boxes = r.boxes
        if boxes is None or len(boxes) == 0:
            print(f"  {Path(r.path).name}: no detections")
            continue
        for box in boxes:
            class_id = int(box.cls)
            class_name = r.names[class_id]
            confidence = float(box.conf)
            print(f"  {Path(r.path).name}: {class_name} ({confidence:.2f})")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Train YOLOv8 dice detector")
    parser.add_argument("--resume", action="store_true",
                        help="Resume training from last checkpoint")
    parser.add_argument("--evaluate", action="store_true",
                        help="Evaluate best model on test set after training")
    parser.add_argument("--predict", action="store_true",
                        help="Run predictions on sample test images")
    parser.add_argument("--eval-only", action="store_true",
                        help="Skip training and only evaluate existing model")
    parser.add_argument("--predict-only", action="store_true",
                        help="Skip training and only run predictions")
    args = parser.parse_args()

    if args.eval_only:
        evaluate()
        return

    if args.predict_only:
        predict_samples()
        return

    # Train
    train(resume=args.resume)

    # Optionally evaluate and predict after training
    if args.evaluate:
        evaluate()

    if args.predict:
        predict_samples()


if __name__ == "__main__":
    main()