from pathlib import Path
import json

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config():
    if not CONFIG_PATH.exists():
        return {}

    try:
        with CONFIG_PATH.open("r") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return {}


def save_config(data):
    # ensure directory exists
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)

    with CONFIG_PATH.open("w") as f:
        json.dump(data, f)


def get_selected_camera():
    return load_config().get("selected_camera")


def set_selected_camera(src):
    data = load_config()
    data["selected_camera"] = src
    save_config(data)