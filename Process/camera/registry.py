from Process.camera.manager import CameraManager

_camera = None


def get_camera():
    return _camera


def set_camera(src):
    global _camera

    # stop existing camera if running
    if _camera is not None:
        _camera.stop()

    _camera = CameraManager(src=src)
    _camera.start()

    return _camera