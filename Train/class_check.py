# save as check_class.py
from pathlib import Path
import cv2

class_dir = Path("Images/Raw/d4x2")
images = sorted(class_dir.glob("*.jpg"))
print(f"Total d4x2 images: {len(images)}")

# Check sharpness of each
def sharpness(path):
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    return cv2.Laplacian(img, cv2.CV_64F).var()

scores = [(p.name, sharpness(p)) for p in images]
scores.sort(key=lambda x: x[1])

print("\n10 blurriest d4x2 images:")
for name, score in scores[:10]:
    print(f"  {name}: {score:.1f}")

print("\n10 sharpest d4x2 images:")
for name, score in scores[-10:]:
    print(f"  {name}: {score:.1f}")