# Motion Camera

A motion detection security camera system with live streaming and automatic recording.

## Features

- Live camera feed via Socket.IO to browser
- Motion detection with configurable threshold
- Automatic recording when motion is detected
- Rolling buffer captures footage before motion starts
- MP4 export with timestamps via FFmpeg
- HTTPS support with SSL certificates
- User login with Flask-Login and SQLite
- Multi-camera support

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   
2. Copy `.env_example` to `.env` and configure settings

3. Generate SSL certificates (optional, for HTTPS):
   Configure `SSL_KEY_FILE` and `SSL_KEY_FILE` in `.env`

   ```bash
   python generate_pem.py
   ```

3. Generate basic database
   Make sure to set `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `.env`
   ```bash
   python generate_db.py
   ```


4. Run the server:
   ```bash
   python app.py
   ```

5. Open browser to `https://localhost:8443`

## Project Structure

- `app.py` - Flask server
- `canera.py` - Camera capture, motion detection, and recording
- `templates/` - Browser UI template
- `static/` - Static files
- `recordings/` - Saved motion recordings
- `.buffer/` - Temporary frames during export


## Data Files (for YOLOv3 object detection)

- https://pjreddie.com/media/files/yolov3.weights
- https://github.com/pjreddie/darknet/blob/master/cfg/yolov3.cfg
- https://github.com/pjreddie/darknet/blob/master/data/coco.names
