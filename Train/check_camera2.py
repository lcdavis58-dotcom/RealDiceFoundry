import cv2

cap = cv2.VideoCapture(1, cv2.CAP_MSMF)

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

ret, frame = cap.read()
if ret:
    print(f"Frame shape after forcing 1280x720: {frame.shape}")

cap.release()