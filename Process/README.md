# Real Dice Foundry

A Python Flask-based API for:

* 🎲 Dice roll simulation
* 📷 Camera streaming and capture

---

## 🚀 Getting Started

### 1. Create virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # mac/linux
.venv\\Scripts\\activate      # windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

```bash
python -m Process.app
```

---

## 🧪 Running Tests

```bash
python -m pytest
```

---

## 🧠 Project Structure

```text
Process/
  app.py              # app factory
  dice/               # dice API
  camera/             # camera API
  tests/              # unit tests
```

---

## 📡 API Overview

### Dice API

* POST /dice/generate

### Camera API

* GET /camera/frame
* GET /camera/stream
* GET /camera/health
* GET /camera/devices
* POST /camera/select

👉 See full API docs below

---

