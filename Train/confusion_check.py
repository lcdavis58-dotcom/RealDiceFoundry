# save as confusion_check.py
from ultralytics import YOLO
from pathlib import Path
import json

model = YOLO("runs/detect/runs/d4-6-10-20_v11/weights/best.pt")

# Check specific failing classes
problem_classes = ["d20x11", "d20x12", "d20x18"]

for class_name in problem_classes:
    test_images = list(Path(f"Images/Test/images").iterdir())
    
    # Filter to just this class by checking label files
    class_images = []
    for img in test_images:
        label = Path("Images/Test/labels") / img.with_suffix(".txt").name
        if label.exists():
            content = label.read_text().strip()
            if content:
                class_id = int(content.split()[0])
                if model.names[class_id] == class_name:
                    class_images.append(img)
    
    if not class_images:
        print(f"{class_name}: no test images found")
        continue
    
    results = model.predict(
        source=class_images,
        conf=0.1,  # low threshold to catch all predictions
        verbose=False,
        device=0
    )
    
    predictions = {}
    no_detection = 0
    
    for r in results:
        if r.boxes is None or len(r.boxes) == 0:
            no_detection += 1
            continue
        # Take highest confidence prediction
        best = max(r.boxes, key=lambda b: float(b.conf))
        predicted = r.names[int(best.cls)]
        predictions[predicted] = predictions.get(predicted, 0) + 1
    
    print(f"\n{class_name} ({len(class_images)} test images):")
    print(f"  No detection: {no_detection}")
    for pred, count in sorted(predictions.items(), key=lambda x: -x[1]):
        marker = "✓" if pred == class_name else "✗"
        print(f"  {marker} Predicted {pred}: {count}")