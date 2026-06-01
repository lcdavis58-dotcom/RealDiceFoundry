import pytest
import tempfile
import numpy as np
from unittest.mock import patch
from pathlib import Path


@pytest.fixture
def client():
    from Process.app import create_app
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


#---------------------------------------Helper Functions--------------------------------------------------
def fake_jpeg_bytes():
    return b"\xff\xd8\xff\xe0" + b"fakejpegdata" + b"\xff\xd9"

#---------------------------------------Helper Functions End----------------------------------------------

#---------------------------------------Tests-------------------------------------------------------------
@patch("Process.camera.routes.get_camera")
def test_get_frame_success(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.get_jpeg_frame.return_value = fake_jpeg_bytes()

    response = client.get("/camera/frame")

    assert response.status_code == 200
    assert response.content_type == "image/jpeg"
    assert response.data.startswith(b"\xff\xd8")  # JPEG header


@patch("Process.camera.routes.get_camera")
def test_get_frame_no_camera(mock_get_camera, client):
    mock_get_camera.return_value = None

    response = client.get("/camera/frame")
    data = response.get_json()
    assert "error" in data
    assert response.status_code == 400

@patch("Process.camera.routes.get_camera")
def test_get_frame_no_frame(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.get_jpeg_frame.return_value = None

    response = client.get("/camera/frame")

    assert response.status_code == 503
    data = response.get_json()

    assert "error" in data


@patch("Process.camera.routes.get_camera")
def test_health_running(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.is_running.return_value = True
    mock_camera.get_frame.return_value = np.zeros((10, 10, 3), dtype=np.uint8)

    response = client.get("/camera/health")

    assert response.status_code == 200
    data = response.get_json()

    assert data["status"] == "running"
    assert data["has_frame"] is True


@patch("Process.camera.routes.get_camera")
def test_health_stopped(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.is_running.return_value = False
    mock_camera.get_frame.return_value = None

    response = client.get("/camera/health")

    assert response.status_code == 200
    data = response.get_json()

    assert data["status"] == "stopped"
    assert data["has_frame"] is False


@patch("Process.camera.routes.get_camera")
def test_stream_response(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.get_jpeg_frame.return_value = fake_jpeg_bytes()

    response = client.get("/camera/stream")

    assert response.status_code == 200
    assert "multipart/x-mixed-replace" in response.content_type


@patch("Process.camera.routes.get_camera")
def test_stream_yields_frames(mock_get_camera, client):
    mock_camera = mock_get_camera.return_value
    mock_camera.get_jpeg_frame.return_value = fake_jpeg_bytes()

    response = client.get("/camera/stream")

    chunk = next(response.response)

    assert b"Content-Type: image/jpeg" in chunk
    assert b"\xff\xd8" in chunk  # JPEG header


@patch("Process.camera.routes.set_camera")
@patch("Process.camera.routes.set_selected_camera")
def test_select_camera_success(mock_save, mock_set, client):
    response = client.post("/camera/select", json={"src": 2})

    assert response.status_code == 200
    data = response.get_json()

    assert "message" in data
    mock_set.assert_called_once_with(2)
    mock_save.assert_called_once_with(2)


def test_select_camera_missing_src(client):
    response = client.post("/camera/select", json={})

    assert response.status_code == 400
    data = response.get_json()

    assert "error" in data


def test_select_camera_invalid_src(client):
    response = client.post("/camera/select", json={"src": "bad"})

    assert response.status_code == 400
    data = response.get_json()

    assert "error" in data


@patch("Process.camera.routes.set_camera")
def test_select_camera_internal_error(mock_set, client):
    mock_set.side_effect = Exception("Camera failure")

    response = client.post("/camera/select", json={"src": 1})

    assert response.status_code == 500
    data = response.get_json()

    assert "error" in data


@patch("Process.camera.routes.probe_camera")
@patch("Process.camera.routes.get_selected_camera")
def test_devices_basic(mock_selected, mock_probe, client):
    mock_selected.return_value = None

    mock_probe.side_effect = [
        {"index": 0, "preview": "abc"},
        {"index": 1, "preview": "def"},
        None,
        None,
        None,
    ]

    response = client.get("/camera/devices")

    assert response.status_code == 200
    data = response.get_json()

    assert len(data["devices"]) == 2


@patch("Process.camera.routes.probe_camera")
@patch("Process.camera.routes.get_selected_camera")
def test_devices_selected_flag(mock_selected, mock_probe, client):
    mock_selected.return_value = 2

    mock_probe.side_effect = [
        {"index": 0, "preview": "abc"},
        None,
        {"index": 2, "preview": "xyz"},
        None,
        None,
    ]

    response = client.get("/camera/devices")
    data = response.get_json()

    devices = data["devices"]

    selected = [d for d in devices if d["selected"]]

    assert len(selected) == 1
    assert selected[0]["index"] == 2


@patch("Process.camera.routes.probe_camera")
@patch("Process.camera.routes.get_selected_camera")
def test_devices_none_available(mock_selected, mock_probe, client):
    mock_selected.return_value = None
    mock_probe.return_value = None

    response = client.get("/camera/devices")
    data = response.get_json()

    assert response.status_code == 200
    assert data["devices"] == []


def test_config_persistence(monkeypatch):
    import Process.camera.config as config
    import tempfile, os

    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = Path(tmp_dir) / "config.json"
        monkeypatch.setattr(config, "CONFIG_PATH", test_file)

        config.set_selected_camera(3)
        result = config.get_selected_camera()

        assert result == 3


def test_config_no_file(monkeypatch):
    import Process.camera.config as config
    import tempfile

    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = Path(tmp_dir) / "config.json"
        monkeypatch.setattr(config, "CONFIG_PATH", test_file)

        result = config.get_selected_camera()

        assert result is None
#---------------------------------------Tests End--------------------------------------------------