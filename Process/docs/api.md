# API Documentation

---

## 🎲 Dice API

### POST /dice/generate

Generate dice roll results.

### Request Example

```json
{
  "0": { "dX": 10, "count": 3, "damage_type": "A" }
}
```

### Rules

* dX must be one of: [2, 4, 6, 8, 10, 12, 20, 100]
* count must be between 0 and 20
* Maximum 20 entries per request

### Response Example

```json
{
  "0": {
    "damage_type": "A",
    "values": [3, 7, 1]
  }
}
```

### Curl Example

```bash
curl -X POST http://localhost:5000/dice/generate \
  -H "Content-Type: application/json" \
  -d '{"0": {"dX": 6, "count": 2, "damage_type": "fire"}}'
```

### Error Example

```json
{
  "error": "Invalid request",
  "details": []
}
```

---

## 📷 Camera API

### GET /camera/frame

Returns a single JPEG frame.

### Curl Example

```bash
curl http://localhost:5000/camera/frame --output frame.jpg
```

---

### GET /camera/stream

Streams live camera feed using multipart MJPEG.

### HTML Example

```html
<img src="http://localhost:5000/camera/stream" />
```

### Curl Example

```bash
curl http://localhost:5000/camera/stream
```

---

### GET /camera/health

Returns camera status.

### Response Example

```json
{
  "status": "running",
  "has_frame": true
}
```

### Curl Example

```bash
curl http://localhost:5000/camera/health
```

---

### GET /camera/devices

Lists available camera devices.

### Response Example

```json
{
  "devices": [
    { "index": 0, "selected": false },
    { "index": 2, "selected": true }
  ]
}
```

### Curl Example

```bash
curl http://localhost:5000/camera/devices
```

---

### POST /camera/select

Select active camera.

### Request Example

```json
{
  "src": 2
}
```

### Response Example

```json
{
  "message": "Camera set to 2"
}
```

### Curl Example

```bash
curl -X POST http://localhost:5000/camera/select \
  -H "Content-Type: application/json" \
  -d '{"src": 2}'
```

### Error Example

```json
{
  "error": "Invalid request"
}

---

## 🧠 Notes

- Streaming uses multipart MJPEG
- Camera reconnect logic is handled automatically
- Multiple clients can consume the same stream efficiently

---

## 🚀 Future Improvements

- Web UI for camera preview and selection
- ML integration for dice recognition
- API authentication
- OpenAPI/Swagger documentation

```
