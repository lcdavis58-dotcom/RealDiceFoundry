import cv2
import threading
import time
import numpy as np


class CameraManager:
    def __init__(self, src=0):
        self.src = src
        self.cap = None
        self.frame = None
        self.lock = threading.Lock()
        self.running = False
        self.thread = None
        self.jpeg_frame = None
        self.annotated_jpeg_frame = None
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        self.reconnect_delay = 1
        self._inference_enabled = False
        self._inference_frame_count = 0

    def enable_inference(self):
        """Enable live YOLO annotation on the stream."""
        self._inference_enabled = True

    def disable_inference(self):
        """Disable live YOLO annotation."""
        self._inference_enabled = False

    def _open_camera(self):
        # Match exactly what live_predict.py uses
        self.cap = cv2.VideoCapture(self.src, cv2.CAP_MSMF)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.src)
        if not self.cap.isOpened():
            self.cap = None
            return False
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return True

    def _reconnect(self):
        self.reconnect_attempts += 1
        if self.reconnect_attempts > self.max_reconnect_attempts:
            return False
        time.sleep(self.reconnect_delay)
        if self.cap:
            self.cap.release()
        return self._open_camera()

    def start(self):
        if self.running:
            return
        # Open camera in the calling thread (main thread) before starting background thread
        # MSMF on Windows can fail when opened from a non-main thread
        self._open_camera()
        if self.cap is None:
            print(f"Warning: Could not open camera {self.src} in main thread", flush=True)
        self.running = True
        self.thread = threading.Thread(target=self._update_frames, daemon=True)
        self.thread.start()

    def _update_frames(self):
        while self.running:
            # If cap failed to open in main thread, try reconnecting
            if self.cap is None:
                if not self._reconnect():
                    time.sleep(self.reconnect_delay)
                    continue

            success, frame = self.cap.read()
            if not success or frame is None:
                if self.cap:
                    self.cap.release()
                self.cap = None
                continue

            self.reconnect_attempts = 0

            success_encode, buffer = cv2.imencode('.jpg', frame)
            if not success_encode:
                continue

            jpeg_bytes = buffer.tobytes()

            annotated_bytes = None
            self._inference_frame_count += 1
            if self._inference_enabled and self._inference_frame_count % 3 == 0:
                try:
                    from Process.dice.model import get_model, annotate_frame
                    model = get_model()
                    results = model.predict(
                        source=frame,
                        conf=0.5,
                        verbose=False,
                        device=0
                    )
                    annotated = annotate_frame(frame, results)
                    _, ann_buffer = cv2.imencode('.jpg', annotated)
                    annotated_bytes = ann_buffer.tobytes()
                except Exception as e:
                    print(f"Inference error: {e}", flush=True)
                    annotated_bytes = jpeg_bytes

            with self.lock:
                self.frame = frame
                self.jpeg_frame = jpeg_bytes
                self.annotated_jpeg_frame = annotated_bytes or jpeg_bytes

            time.sleep(0.01)            

    def get_frame(self):
        with self.lock:
            if self.frame is None:
                return None
            return self.frame.copy()

    def get_jpeg_frame(self):
        with self.lock:
            if self.jpeg_frame is None:
                return None
            return self.jpeg_frame

    def get_annotated_jpeg_frame(self):
        """Get the latest JPEG frame with YOLO annotations overlaid."""
        with self.lock:
            if self.annotated_jpeg_frame is None:
                return self.jpeg_frame  # fallback to plain
            return self.annotated_jpeg_frame

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
        if self.cap:
            self.cap.release()

    def is_running(self):
        return self.running