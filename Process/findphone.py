import cv2
import time

index = 2
cap = cv2.VideoCapture(index, cv2.CAP_MSMF)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

start = time.time()
for attempt in range(30):
    success, frame = cap.read()
    max_val = frame.max() if frame is not None else 0
    elapsed = time.time() - start
    print(f"Attempt {attempt} at {elapsed:.2f}s: success={success}, max={max_val}")
    if max_val > 10:
        print("Got valid frame!")
        break
    time.sleep(0.2)

cap.release()