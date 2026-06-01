import cv2

cap = cv2.VideoCapture(1, cv2.CAP_MSMF)

if cap.isOpened():
    width  = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    fps    = cap.get(cv2.CAP_PROP_FPS)
    print(f"Camera resolution: {int(width)} x {int(height)}")
    print(f"FPS: {fps}")
    
    # Also check actual frame size from a real capture
    ret, frame = cap.read()
    if ret:
        print(f"Actual frame shape: {frame.shape}")  # (height, width, channels)
else:
    print("Could not open camera")

cap.release()