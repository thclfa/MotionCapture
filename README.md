# Motion Camera

A motion detection security camera system with live streaming and automatic recording.

## Features

- Live camera feed via WebSocket to browser
- Motion detection with configurable threshold
- Automatic recording when motion is detected
- Rolling buffer captures footage before motion starts
- MP4 export with timestamps via FFmpeg
- HTTPS support with SSL certificates
- Multi-camera support

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Copy `.env_example` to `.env` and configure settings

3. Generate SSL certificates (optional, for HTTPS):"
   ```bash
   python generate_pem.py
   ```

4. Run the server:
   ```bash
   python web.py
   ```

5. Open browser to `https://localhost:8443`

## Project Structure

- `web.py` - Web server with WebSocket streaming
- `security_system.py` - Camera capture, motion detection, and recording
- `views/home.tpl` - Browser UI template
- `recordings/` - Saved motion recordings
- `ffmpeg_buffer/` - Temporary frames during export

## Configuration (.env)

```
CAMERA_ID=0
BOTTLE_USE_HTTPS=1
BOTTLE_PORT=8443
SSL_CERT_FILE=cert.pem
SSL_KEY_FILE=key.pem
```

## Data Files (for YOLOv3 object detection)

- https://pjreddie.com/media/files/yolov3.weights
- https://github.com/pjreddie/darknet/blob/master/cfg/yolov3.cfg
- https://github.com/pjreddie/darknet/blob/master/data/coco.names

## Requirements

- Python 3.10+
- OpenCV
- FFmpeg (for video export)
- gevent, bottle, gevent-websocket
