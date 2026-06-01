import numpy as np
from unittest.mock import MagicMock, patch
from Process.camera.manager import CameraManager


@patch("Process.camera.manager.cv2.imencode")
@patch("Process.camera.manager.time.sleep")
def test_update_frames_success(mock_sleep, mock_imencode):
    manager = CameraManager(src=0)

    fake_frame = np.zeros((10, 10, 3), dtype=np.uint8)

    # mock camera
    mock_cap = MagicMock()
    mock_cap.read.side_effect = [
        (True, fake_frame),
        Exception("stop loop")  # break loop
    ]

    manager.cap = mock_cap
    manager.running = True

    # mock encoding
    mock_imencode.return_value = (True, MagicMock(tobytes=lambda: b"jpeg"))

    try:
        manager._update_frames()
    except Exception:
        pass

    assert manager.frame is not None
    assert manager.jpeg_frame == b"jpeg"


@patch("Process.camera.manager.time.sleep")
def test_update_frames_read_failure_triggers_reconnect(mock_sleep):
    manager = CameraManager(src=0)
    mock_cap = MagicMock()
    mock_cap.read.side_effect = [
        (False, None),
    ]
    manager.cap = mock_cap
    manager.running = True

    def stop_loop(*args, **kwargs):
        manager.running = False
        return False

    manager._reconnect = MagicMock(side_effect=stop_loop)
    manager._update_frames()
    assert manager._reconnect.called

@patch("Process.camera.manager.time.sleep")
def test_update_frames_reconnect_when_no_cap(mock_sleep):
    manager = CameraManager(src=0)

    manager.cap = None
    manager.running = True

    manager._reconnect = MagicMock(side_effect=[
        False,
        Exception("stop loop")
    ])

    try:
        manager._update_frames()
    except Exception:
        pass

    assert manager._reconnect.called


@patch("Process.camera.manager.cv2.imencode")
@patch("Process.camera.manager.time.sleep")
def test_reconnect_attempts_reset(mock_sleep, mock_imencode):
    manager = CameraManager(src=0)

    fake_frame = np.zeros((10, 10, 3), dtype=np.uint8)

    manager.reconnect_attempts = 3

    mock_cap = MagicMock()
    mock_cap.read.side_effect = [
        (True, fake_frame),
        Exception("stop loop")
    ]

    manager.cap = mock_cap
    manager.running = True

    mock_imencode.return_value = (True, MagicMock(tobytes=lambda: b"jpeg"))

    try:
        manager._update_frames()
    except Exception:
        pass

    assert manager.reconnect_attempts == 0