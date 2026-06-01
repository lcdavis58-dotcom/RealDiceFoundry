from flask import Flask, jsonify
from flask_cors import CORS
from flask_smorest import Api
from marshmallow import ValidationError as MarshmallowValidationError
from werkzeug.exceptions import UnprocessableEntity


from Process.camera.config import get_selected_camera
from Process.camera.registry import set_camera

import os
import time
os.environ["YOLO_TELEMETRY"] = "False"
os.environ["ULTRALYTICS_TELEMETRY"] = "0"
os.environ["YOLO_OFFLINE"] = "1"


def create_app():
    print("create_app() called", flush=True)
    app = Flask(__name__)
    CORS(app)

    app.config["API_TITLE"] = "Real Dice Foundry API"
    app.config["API_VERSION"] = "v1"
    app.config["OPENAPI_VERSION"] = "3.0.3"
    app.config["OPENAPI_URL_PREFIX"] = "/docs"
    app.config["OPENAPI_SWAGGER_UI_PATH"] = "/swagger"
    app.config["OPENAPI_SWAGGER_UI_URL"] = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"

    api = Api(app)

    from Process.dice.routes import bp as dice_bp
    from Process.camera.routes import bp as camera_bp

    api.register_blueprint(dice_bp)
    api.register_blueprint(camera_bp)

    import threading
    print(f"create_app() called from thread: {threading.current_thread().name}", flush=True)

    # Load YOLO model FIRST before camera starts
    # This prevents CUDA context conflict between OpenCV and PyTorch
    try:
        from Process.dice.model import get_model
        print("Loading YOLO model before camera start...", flush=True)
        get_model()
        print("YOLO model ready", flush=True)
    except Exception as e:
        print(f"Warning: Could not preload YOLO model: {e}", flush=True)

    # Start camera AFTER model is loaded
    time.sleep(2)
    saved_src = get_selected_camera()
    print(f"saved camera src: {saved_src}", flush=True)
    if saved_src is not None:
        try:
            print("Setting camera...", flush=True)
            cam = set_camera(saved_src)
            print("Camera set", flush=True)
            cam.enable_inference()
            print("Inference enabled", flush=True)
        except Exception as e:
            print(f"Warning: Camera setup failed: {e}", flush=True)

    @app.errorhandler(UnprocessableEntity)
    def handle_422(e):
        return jsonify({
            "error": "Invalid request",
            "details": str(getattr(e, "data", {}))
        }), 400

    @app.errorhandler(MarshmallowValidationError)
    def handle_marshmallow_error(e):
        return jsonify({
            "error": "Invalid request",
            "details": e.messages
        }), 400

    return app

if __name__ == '__main__':
    from multiprocessing import freeze_support
    freeze_support()
    app = create_app()
    app.run(debug=True, use_reloader=False)