import cv2
from pathlib import Path

# Check a sample raw image
sample = next(Path("Images/Raw/d20x11").glob("*.jpg"))
img = cv2.imread(str(sample))
print(f"Training image size: {img.shape}")  # (height, width, channels)