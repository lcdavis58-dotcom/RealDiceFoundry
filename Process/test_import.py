import os
os.environ["YOLO_TELEMETRY"] = "False"
os.environ["ULTRALYTICS_TELEMETRY"] = "0"
os.environ["YOLO_OFFLINE"] = "1"

import time
t = time.time()
from ultralytics import YOLO
print(f"Import took: {time.time()-t:.2f}s")