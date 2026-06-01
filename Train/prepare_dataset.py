"""
prepare_dataset.py
Converts labelme JSON annotations to YOLO format and splits
the dataset into Train/Validate/Test sets.

Usage:
    python prepare_dataset.py --classes d4x1,d4x2,d4x3,d4x4
    python prepare_dataset.py --classes d4x1,d4x2,d4x3,d4x4 --split 0.7,0.2,0.1
"""

import json
import shutil
import argparse
import random
from pathlib import Path

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

RAW_DIR = Path("Images/Raw")
TRAIN_DIR = Path("Images/Train")
VAL_DIR = Path("Images/Validate")
TEST_DIR = Path("Images/Test")

DEFAULT_SPLIT = (0.7, 0.2, 0.1)  # train, validate, test

# ─────────────────────────────────────────────
# Conversion
# ─────────────────────────────────────────────

def convert_labelme_to_yolo(json_path: Path, class_list: list[str]) -> str | None:
    """
    Convert a single labelme JSON file to a YOLO format label string.
    Returns None if the file has no valid shapes.

    YOLO format per line:
        class_id cx cy width height
    All values normalized to 0-1 relative to image dimensions.
    """
    with open(json_path, "r") as f:
        data = json.load(f)

    img_w = data.get("imageWidth")
    img_h = data.get("imageHeight")

    if not img_w or not img_h:
        print(f"  Warning: missing image dimensions in {json_path.name}")
        return None

    lines = []
    for shape in data.get("shapes", []):
        label = shape.get("label")
        shape_type = shape.get("shape_type")
        points = shape.get("points", [])

        if label not in class_list:
            print(f"  Warning: unknown label '{label}' in {json_path.name} — skipping")
            continue

        if shape_type != "rectangle" or len(points) != 2:
            print(f"  Warning: non-rectangle shape in {json_path.name} — skipping")
            continue

        class_id = class_list.index(label)

        # labelme rectangle: [[x1,y1], [x2,y2]]
        x1, y1 = points[0]
        x2, y2 = points[1]

        # Ensure correct order (labelme can store corners in any order)
        x_min = min(x1, x2)
        x_max = max(x1, x2)
        y_min = min(y1, y2)
        y_max = max(y1, y2)

        # Convert to YOLO normalized center format
        cx = ((x_min + x_max) / 2) / img_w
        cy = ((y_min + y_max) / 2) / img_h
        w  = (x_max - x_min) / img_w
        h  = (y_max - y_min) / img_h

        lines.append(f"{class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")

    return "\n".join(lines) if lines else None


# ─────────────────────────────────────────────
# Split and copy
# ─────────────────────────────────────────────

def split_and_copy(
    class_list: list[str],
    split: tuple[float, float, float],
    seed: int = 42
):
    """
    For each class, collect all labeled image/label pairs,
    shuffle them, split into train/val/test, and copy to
    the correct output directories.
    """
    random.seed(seed)

    train_ratio, val_ratio, test_ratio = split
    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6, \
        "Split ratios must sum to 1.0"

    # Create output directories
    for split_dir in [TRAIN_DIR, VAL_DIR, TEST_DIR]:
        (split_dir / "images").mkdir(parents=True, exist_ok=True)
        (split_dir / "labels").mkdir(parents=True, exist_ok=True)

    total_stats = {"train": 0, "validate": 0, "test": 0, "skipped": 0}

    for class_name in class_list:
        class_dir = RAW_DIR / class_name
        if not class_dir.exists():
            print(f"Warning: class folder not found: {class_dir}")
            continue

        # Find all images in this class folder
        images = sorted([
            f for f in class_dir.iterdir()
            if f.suffix.lower() in (".jpg", ".jpeg", ".png")
        ])

        if not images:
            print(f"Warning: no images found in {class_dir}")
            continue

        # Convert JSON to YOLO and collect valid pairs
        valid_pairs = []  # [(image_path, yolo_label_string)]

        for img_path in images:
            json_path = img_path.with_suffix(".json")
            if not json_path.exists():
                print(f"  Skipping {img_path.name} — no label file found")
                total_stats["skipped"] += 1
                continue

            yolo_label = convert_labelme_to_yolo(json_path, class_list)
            if yolo_label is None:
                print(f"  Skipping {img_path.name} — empty or invalid label")
                total_stats["skipped"] += 1
                continue

            valid_pairs.append((img_path, yolo_label))

        if not valid_pairs:
            print(f"No valid labeled images for class {class_name}")
            continue

        # Shuffle for random split
        random.shuffle(valid_pairs)

        n = len(valid_pairs)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        # Test gets the remainder to avoid rounding losses
        n_test = n - n_train - n_val

        splits = {
            "train":    (valid_pairs[:n_train], TRAIN_DIR),
            "validate": (valid_pairs[n_train:n_train + n_val], VAL_DIR),
            "test":     (valid_pairs[n_train + n_val:], TEST_DIR),
        }

        print(f"\n{class_name}: {n} images → "
              f"train={n_train}, val={n_val}, test={n_test}")

        for split_name, (pairs, dest_dir) in splits.items():
            for img_path, yolo_label in pairs:
                # Copy image
                dest_img = dest_dir / "images" / img_path.name
                shutil.copy2(img_path, dest_img)

                # Write YOLO label file
                dest_label = dest_dir / "labels" / img_path.with_suffix(".txt").name
                dest_label.write_text(yolo_label)

            total_stats[split_name] += len(pairs)

    return total_stats


# ─────────────────────────────────────────────
# Dataset YAML
# ─────────────────────────────────────────────

def write_dataset_yaml(class_list: list[str]):
    """
    Write the dataset.yaml file that YOLOv8 needs for training.
    """
    yaml_content = f"""# Real Dice Foundry — YOLOv8 Dataset Config
path: {Path('Images').resolve().as_posix()}
train: Train/images
val: Validate/images
test: Test/images

nc: {len(class_list)}
names: {class_list}
"""
    yaml_path = Path("dataset.yaml")
    yaml_path.write_text(yaml_content)
    print(f"\nDataset config written to {yaml_path.resolve()}")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Prepare dice dataset for YOLOv8 training")
    parser.add_argument(
        "--classes",
        required=True,
        help="Comma-separated list of class names e.g. d4x1,d4x2,d4x3,d4x4"
    )
    parser.add_argument(
        "--split",
        default="0.7,0.2,0.1",
        help="Train/validate/test split ratios (default: 0.7,0.2,0.1)"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducible splits (default: 42)"
    )
    args = parser.parse_args()

    class_list = [c.strip() for c in args.classes.split(",")]
    split = tuple(float(x) for x in args.split.split(","))

    if len(split) != 3:
        print("Error: --split requires exactly three values e.g. 0.7,0.2,0.1")
        return

    print(f"Classes: {class_list}")
    print(f"Split: train={split[0]}, val={split[1]}, test={split[2]}")
    print(f"Processing {len(class_list)} classes...")

    stats = split_and_copy(class_list, split, args.seed)
    write_dataset_yaml(class_list)

    print(f"\n{'─' * 40}")
    print(f"Dataset preparation complete:")
    print(f"  Train:    {stats['train']} images")
    print(f"  Validate: {stats['validate']} images")
    print(f"  Test:     {stats['test']} images")
    print(f"  Skipped:  {stats['skipped']} images")
    print(f"{'─' * 40}")


if __name__ == "__main__":
    main()