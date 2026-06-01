from flask import Response, jsonify, request
from flask_smorest import Blueprint
import cv2
import base64
from Process.camera.manager import CameraManager
from Process.camera.registry import set_camera, get_camera
from Process.camera.config import set_selected_camera, get_selected_camera
import time
import atexit
import subprocess
import json
import threading
import concurrent.futures

bp = Blueprint(
    "camera",
    __name__,
    url_prefix="/camera",
    description="Camera operations"
)

_open_caps = []
_caps_lock = threading.Lock()

def shutdown():
    cam = get_camera()
    if cam:
        cam.stop()

atexit.register(shutdown)


def get_available_camera_indices():
    """Use PowerShell to get exact camera count — no guessing."""
    try:
        cmd = [
            "powershell", "-NoProfile", "-Command",
            "Get-PnpDevice -Class Camera -Status OK | Select-Object FriendlyName | ConvertTo-Json"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if result.returncode != 0 or not result.stdout.strip():
            return list(range(5))
        
        data = json.loads(result.stdout.strip())
        if isinstance(data, dict):
            data = [data]
        
        count = len(data)
        print(f"PowerShell found {count} cameras: {[d.get('FriendlyName') for d in data]}")
        return list(range(count))
    except Exception as e:
        print(f"Camera enumeration failed: {e}, scanning 0-4")
        return list(range(5))


def probe_camera(index):
    cap = cv2.VideoCapture(index, cv2.CAP_MSMF)

    if not cap.isOpened():
        cap.release()
        return None

    with _caps_lock:
        _open_caps.append(cap)

    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

        success, frame = cap.read()

        if not success or frame is None or frame.max() <= 10:
            return None

        frame = cv2.resize(frame, (320, 240))
        _, buffer = cv2.imencode('.jpg', frame)
        encoded = base64.b64encode(buffer.tobytes()).decode('utf-8')
        return {"index": index, "preview": encoded}
    finally:
        cap.release()
        with _caps_lock:
            try:
                _open_caps.remove(cap)
            except ValueError:
                pass



def release_all_caps():
    """Force release any camera handles left open by timed-out requests."""
    with _caps_lock:
        for cap in _open_caps:
            try:
                cap.release()
            except Exception:
                pass
        _open_caps.clear()

@bp.before_app_request
def ensure_camera_running():
    camera = get_camera()

    if camera is None:
        return

    if not camera.is_running():
        camera.start()


@bp.after_request
def add_headers(response):
    response.headers["Cache-Control"] = "no-cache"
    return response


@bp.route('/devices', methods=['GET'])
@bp.doc(description="List available camera devices with preview images")
def list_devices():
    release_all_caps()

    selected = get_selected_camera()
    devices = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(probe_camera, i): i for i in range(5)}
        for future in concurrent.futures.as_completed(futures):
            try:
                result = future.result()
                if result:
                    result["selected"] = (result["index"] == selected)
                    devices.append(result)
            except Exception:
                pass

    devices.sort(key=lambda d: d["index"])
    return {"devices": devices}


@bp.route('/select', methods=['POST'])
@bp.doc(description="Select active camera source")
def select_camera():
    data = request.get_json()

    if not data or "src" not in data:
        return {"error": "Missing 'src'"}, 400

    try:
        src = int(data["src"])
    except ValueError:
        return {"error": "Invalid src"}, 400

    try:
        set_camera(src)
        set_selected_camera(src)
    except Exception as e:
        return {"error": "Failed to set camera"}, 500

    return {"message": f"Camera set to {src}"}


@bp.route('/frame', methods=['GET'])
@bp.response(200, description="JPEG image")
@bp.doc(description="Get a single frame from the camera")
def get_frame():
    camera = get_camera()

    if camera is None:
        return {"error": "Camera not initialized"}, 400

    jpeg = camera.get_jpeg_frame()

    if jpeg is None:
        return {"error": "No frame available"}, 503

    return Response(jpeg, mimetype='image/jpeg')

def generate_stream():
    camera = get_camera()
    try:
        while True:
            if camera is None or not camera.is_running():
                time.sleep(0.1)
                camera = get_camera()
                continue

            frame = camera.get_jpeg_frame()

            if frame is None:
                time.sleep(0.01)
                continue

            yield (
                b'--frame\r\n'
                b'Content-Type: image/jpeg\r\n\r\n' +
                frame +
                b'\r\n'
            )

            time.sleep(1/30)

    except GeneratorExit:
        return

@bp.route('/stream', methods=['GET'])
@bp.doc(description="MJPEG stream. Use in an <img> tag or video client")
def stream():
    return Response(
        generate_stream(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@bp.route('/health', methods=['GET'])
@bp.doc(description="Get camera health status")
def health():
    camera = get_camera()

    if camera is None:
        return {
            "status": "not_initialized",
            "has_frame": False
        }

    return {
        "status": "running" if camera.is_running() else "stopped",
        "has_frame": camera.get_frame() is not None
    }


@bp.route('/annotated-frame', methods=['GET'])
@bp.doc(description="Get a single annotated JPEG frame with YOLO dice detections overlaid")
def get_annotated_frame():
    camera = get_camera()
    if camera is None:
        return {"error": "Camera not initialized"}, 400

    jpeg = camera.get_annotated_jpeg_frame()
    if jpeg is None:
        return {"error": "No frame available"}, 503

    return Response(jpeg, mimetype='image/jpeg')


@bp.route('/annotated-stream', methods=['GET'])
@bp.doc(description="MJPEG stream with YOLO dice detections overlaid")
def annotated_stream():
    def generate():
        camera = get_camera()
        try:
            while True:
                if camera is None or not camera.is_running():
                    time.sleep(0.1)
                    camera = get_camera()
                    continue
                frame = camera.get_annotated_jpeg_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                yield (
                    b'--frame\r\n'
                    b'Content-Type: image/jpeg\r\n\r\n' +
                    frame +
                    b'\r\n'
                )
                time.sleep(1/15)  # 15fps for annotated stream — inference is slower
        except GeneratorExit:
            return

    return Response(
        generate(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@bp.route('/inference', methods=['POST'])
@bp.doc(description="Enable or disable live inference annotation on the camera stream")
def toggle_inference():
    from flask import request
    data = request.get_json()
    if not data or "enabled" not in data:
        return {"error": "Missing 'enabled' field"}, 400

    camera = get_camera()
    if camera is None:
        return {"error": "Camera not initialized"}, 400

    if data["enabled"]:
        camera.enable_inference()
    else:
        camera.disable_inference()

    return {"inference_enabled": data["enabled"]}