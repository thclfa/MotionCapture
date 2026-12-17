import math
import threading
import logging
from abc import abstractmethod, ABC
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Union, Optional, Deque, Sequence

import cv2
import os
import time
import datetime
import numpy as np

log = logging.getLogger(__name__)

CAMERAS_IN_USE = set([])


class MotionDetector:
    def __init__(self, threshold: float = 1.0, check_interval: int = 30):
        self.threshold = threshold
        self.check_interval = check_interval
        self._lock = threading.Lock()
        self.detecting = False
        self.last_result = False

    def should_check(self, frame_count: int) -> bool:
        return frame_count % self.check_interval == 0 and not self.detecting

    def detect(self, current_frame, previous_frame):
        """Default Detect Motion function"""
        blur = (5, 5)
        small_current = cv2.resize(current_frame.copy(), (160, 120))
        small_latest = cv2.resize(previous_frame.copy(), (160, 120))

        # convert the current frame to grey scale and apply blur.
        cv2_current_frame = cv2.cvtColor(small_current, cv2.COLOR_BGR2GRAY)
        cv2_current_frame = cv2.GaussianBlur(cv2_current_frame, blur, 0)

        # convert the previous frame to grey scale and apply blur.
        cv2_previous_frame = cv2.cvtColor(small_latest, cv2.COLOR_BGR2GRAY)
        cv2_previous_frame = cv2.GaussianBlur(cv2_previous_frame, blur, 0)

        # Calculate the difference between the current and previous frame.
        frame_difference = cv2.absdiff(cv2_current_frame, cv2_previous_frame)
        thresh = cv2.threshold(frame_difference, self.threshold, 255, cv2.THRESH_BINARY)[1]

        # Find contours (motion blobs)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        motion_detected = any(cv2.contourArea(c) > 100 for c in contours)
        return motion_detected, contours


@dataclass
class Camera(ABC):
    def __init__(self, camera_id: int, camera_name: str = None, **kwargs):
        self.camera_id: int = camera_id
        self.camera_name: str = camera_name
        self.capture: Optional[cv2.VideoCapture] = None
        self.ret: Optional[bool] = False
        self.frame: Optional[np.ndarray] = None
        self.frame_raw_previous: Optional[np.ndarray] = None
        self.raw_frame: Optional[np.ndarray] = None
        self.fps: float = 0
        self.frame_count: int = 0
        self.start_time: float = 0
        self.elapsed: float = 0
        self.buffer_rolling: Optional[Deque] = None  # Buffer to contain a few seconds before motion captured
        self.buffer_recording: list = []
        self.running: bool = False  # Flag to control camera loop

        # Motion detector vars
        self.motion_detector: MotionDetector = MotionDetector(**kwargs)
        self.motion_detected: bool = False
        self.motion_active_since: float = 0
        self.motion_last_seen: float = 0
        self.motion_duration_threshold: float = 10.0  # seconds to consider motion ongoing
        self.last_motion_contours: Any = None

    def is_camera_in_use(self) -> bool:
        global CAMERAS_IN_USE
        return self in CAMERAS_IN_USE

    def start(self, show_window=True):
        """Starts the video feed and rolling buffer"""
        if self.is_camera_in_use():
            raise Exception(f"Camera: {self.camera_name if self.camera_name else self.camera_id} is already in use!!!")

        self.capture = cv2.VideoCapture(self.camera_id)

        if not self.capture.isOpened():
            log.warning(f"[SKIP] Camera {self.camera_id} ({self.camera_name}) is not available.")
            return

        CAMERAS_IN_USE.add(self)
        self.fps = 0
        self.frame_count = 0
        self.start_time = time.time()
        self.motion_detector = MotionDetector()
        self.running = True

        frame_buffer_size = int(30 * 60 * 3)  # FPS * seconds * minutes
        self.buffer_rolling = deque(maxlen=frame_buffer_size)

        try:
            while self.running:
                self.ret, self.raw_frame = self.capture.read()

                if not self.ret:
                    log.error(f"Frame read failed. Reinitializing camera '({self.camera_id}) {self.camera_name}'...")
                    self.capture.release()
                    self.capture = cv2.VideoCapture(self.camera_id)
                    continue

                # Calculate basics and add overlay
                current_time = time.time()
                self.elapsed = current_time - self.start_time
                self.frame_count += 1
                self.fps = self.frame_count / self.elapsed if self.elapsed > 0 else 0
                self.frame = self._draw_overlay(self.raw_frame.copy())

                # Motion detection logic
                if self.raw_frame is not None and self.frame_raw_previous is not None:
                    if self.frame_count % self.motion_detector.check_interval == 0:
                        result, contours = self.motion_detector.detect(
                            self.raw_frame,
                            self.frame_raw_previous
                        )
                        self.motion_last_seen = current_time if result else self.motion_last_seen

                        if result:
                            if not self.motion_detected:
                                self.motion_active_since = current_time
                            self.motion_detected = True
                            self.last_motion_contours = contours
                        else:
                            if self.motion_last_seen and current_time - self.motion_last_seen > self.motion_duration_threshold:
                                self.motion_detected = False
                                self.motion_active_since = None
                                self.last_motion_contours = None

                        self.motion_callback(self.motion_detected, self.motion_last_seen, self.motion_active_since)

                # Update rolling buffer if motion is not detected. This buffer will contain a few seconds
                # of footage captured before motion has been detected
                if self.elapsed >= 2.0 and not self.motion_detected:
                    self.buffer_rolling.append((current_time, self.frame_count, self.fps, self.frame))

                # Update latest frame
                self.frame_raw_previous = self.raw_frame

                if show_window:
                    self.show()

                    # Check if window is closed (returns < 0 if closed)
                    if cv2.getWindowProperty('Camera', cv2.WND_PROP_VISIBLE) < 1:
                        log.info("Window closed. Exiting...")
                        break

                # Exit if 'q' is pressed or window is closed
                if show_window and cv2.waitKey(1) & 0xFF == ord('q'):
                    log.info("Pressed 'q'. Exiting...")
                    break

        except KeyboardInterrupt:
            log.exception("Keyboard interrupt. Exiting...")

        finally:
            self.capture.release()
            cv2.destroyAllWindows()
            CAMERAS_IN_USE.discard(self)
            # self.export_buffer_with_ffmpeg()

    def stop(self):
        """Stop the camera and export any pending recording"""
        self.running = False
        if self.capture:
            self.capture.release()
        # Export any pending recording before clearing
        if hasattr(self, '_is_recording') and self._is_recording and self.buffer_recording:
            log.info(f"[{self.camera_name}] Exporting pending recording before shutdown...")
            self._is_recording = False
            self.export_buffer_with_ffmpeg()

    def show(self):
        """Shows the current frame"""
        cv2.imshow(f"Camera: {self.camera_name}", self.frame)

    def motion_callback(self, motion_detected, motion_last_seen, motion_active_since):
        """Handle motion state changes - manage recording"""
        current_time = time.time()

        if motion_detected and not hasattr(self, '_is_recording'):
            # Motion just started - begin recording
            self._is_recording = True
            # Copy pre-motion buffer to recording buffer
            self.buffer_recording = list(self.buffer_rolling)
            log.info(f"[{self.camera_name}] Recording started (pre-buffer: {len(self.buffer_recording)} frames)")

        elif motion_detected and hasattr(self, '_is_recording') and self._is_recording:
            # Motion ongoing - append frame to recording
            self.buffer_recording.append((current_time, self.frame_count, self.fps, self.frame))

        elif not motion_detected and hasattr(self, '_is_recording') and self._is_recording:
            # Motion ended - export and cleanup
            self._is_recording = False
            log.info(f"[{self.camera_name}] Recording stopped ({len(self.buffer_recording)} frames)")
            self.export_buffer_with_ffmpeg()

    def _draw_overlay(self, frame):
        # Draw contours before the status bar
        # if self.motion_detected:
        #     self.draw_motion_boxes(frame, self.last_motion_contours, scale_x=4.0, scale_y=4.0)

        # Add FPS and Timer overlay
        bar_height = 17
        cv2.rectangle(frame, (0, 0), (frame.shape[1], bar_height), (0, 0, 0), -1)  # Black bar

        timer_str = time.strftime("%D, %H:%M:%S%p", time.localtime())
        curr_date = time.strftime("%Y:%M:%D", time.gmtime(self.elapsed))

        cv2.putText(frame,
                    f"Camera: {self.camera_id} ({self.camera_name}) - {timer_str}   FPS: {self.fps:.2f}",
                    (10, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

        if self.motion_detected:
            center = (frame.shape[1] - 15, 10)
            radius = 5
            color = (0, 0, 255)
            cv2.circle(frame, center, radius, color, -1)

        return frame

    @staticmethod
    def _draw_motion_boxes(frame, contours, scale_x, scale_y):
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 100:  # filter out noise
                continue
            x, y, w, h = cv2.boundingRect(cnt)

            # Scale back up to full res
            x = int(x * scale_x)
            y = int(y * scale_y)
            w = int(w * scale_x)
            h = int(h * scale_y)

            # Draw the bounding box
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)

            # Optional: naive classification by area
            label = "Large" if area > 500 else "Small"
            cv2.putText(frame, label, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

    def __eq__(self, other: Union[int, "Camera"]):
        return self.camera_id == (other.camera_id if isinstance(other, Camera) else other)

    def __hash__(self):
        return hash(self.camera_id)


class SecurityCamera(Camera):
    RECORDINGS_DIR = "recordings"
    TEMP_DIR = ".buffer"

    def get_current_filename(self) -> str:
        today_date = datetime.date.today().strftime("%Y_%m_%d")
        today_time = time.strftime("%H-%M-%S", time.localtime())
        return f"D{today_date}__T{today_time}__{self.camera_name}.mp4"

    def export_buffer_with_ffmpeg(self):
        if not self.buffer_recording:
            log.info("Buffer is empty.")
            return

        # Ensure directories exist
        os.makedirs(self.RECORDINGS_DIR, exist_ok=True)
        os.makedirs(self.TEMP_DIR, exist_ok=True)

        # Clean temp directory first
        for f in os.listdir(self.TEMP_DIR):
            os.remove(os.path.join(self.TEMP_DIR, f))

        # Write frames and collect durations
        frame_list = []
        for i, (timestamp, frame_count, fps, frame) in enumerate(self.buffer_recording):
            filename = os.path.join(self.TEMP_DIR, f"frame_{i:04d}.png")
            cv2.imwrite(filename, frame)
            frame_list.append((filename, timestamp))

        if len(frame_list) < 2:
            log.info("Not enough frames to export.")
            return

        # Compute per-frame durations
        durations = []
        for i in range(1, len(frame_list)):
            duration = frame_list[i][1] - frame_list[i - 1][1]
            durations.append(max(duration, 0.001))  # Ensure positive duration
        durations.append(durations[-1])  # Repeat last duration for final frame

        # Create FFmpeg input file with frame durations
        input_txt_path = os.path.join(self.TEMP_DIR, "frames.txt")
        with open(input_txt_path, "w") as f:
            for (filename, _), duration in zip(frame_list, durations):
                f.write(f"file '{os.path.abspath(filename)}'\n")
                f.write(f"duration {duration:.6f}\n")

        # FFmpeg: convert frames.txt to video
        output = os.path.join(self.RECORDINGS_DIR, self.get_current_filename())
        cmd = [
            "ffmpeg",
            "-y",  # Overwrite output
            "-f", "concat",
            "-safe", "0",
            "-i", input_txt_path,
            "-vsync", "vfr",
            "-pix_fmt", "yuv420p",
            output
        ]

        import subprocess
        log.info(f"Running FFmpeg ({len(frame_list)} frames)...")
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            log.info(f"Export complete: {output}")
        except subprocess.CalledProcessError as e:
            log.error(f"FFmpeg failed: {e.stderr.decode() if e.stderr else e}")
        finally:
            # Clean up temp files
            for f in os.listdir(self.TEMP_DIR):
                os.remove(os.path.join(self.TEMP_DIR, f))
            # Clear buffer
            self.buffer_recording.clear()


class SecurityCameraSystem:
    def __init__(self, cameras):
        self.threads: list[threading.Thread] = []
        self.cameras = {
            camera_id: SecurityCamera(camera_id, camera_name)
            for camera_id, camera_name in cameras
        }

    def compute_grid_size(self) -> tuple[int, int]:
        n_cameras = len(self.cameras)
        cols = math.ceil(math.sqrt(n_cameras))
        rows = math.ceil(n_cameras / cols)
        return rows, cols

    def start(self, window_name="Surveillance Grid", show_window=True):
        # Start camera threads
        for _, camera in self.cameras.items():
            t = threading.Thread(target=camera.start, kwargs={'show': False}, daemon=True)
            t.start()
            self.threads.append(t)

        # Start cameras
        grid_size = self.compute_grid_size()
        while True:
            frames = []
            frame_h, frame_w = 480, 640

            # Get resized camera feeds
            for _, camera in self.cameras.items():
                feed = self.get_camera_feed(camera, frame_h, frame_w)
                frames.append(feed)

            # Pad frames if needed
            while len(frames) < grid_size[0] * grid_size[1]:
                frames.append(np.zeros((frame_h, frame_w, 3), dtype=np.uint8))

            # Combine into grid
            rows = []
            for i in range(grid_size[0]):
                row = frames[i * grid_size[1]:(i + 1) * grid_size[1]]
                rows.append(np.hstack(row))
            grid = np.vstack(rows)

            if show_window:
                cv2.imshow(window_name, grid)

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    log.info("Pressed 'q'. Exiting...")
                    break

        if show_window:
            cv2.destroyAllWindows()

    def get_camera_feed(self, camera: Union[int, SecurityCamera], frame_h: int = 480, frame_w: int = 640):
        """Takes camera id or SecurityCamera instance and resize dimensions"""
        def create_unavailable_feed_frame(_camera_id, _camera_name):
            """Creates a frame in place of cameras that have no feed or are unavailable."""
            empty_frame = np.zeros((frame_h, frame_w, 3), dtype=np.uint8)
            text = f"Camera {_camera_id} ({_camera_name}) feed not available"
            font, scale, thickness = cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1

            # Get size of text (width and height)
            (text_width, text_height), _ = cv2.getTextSize(text, font, scale, thickness)

            # Calculate center position
            x, y = (frame_w - text_width) // 2, (frame_h + text_height) // 2  # add text height to baseline

            # Draw the text
            cv2.putText(empty_frame, text, (x, y), font, scale, (255, 255, 255), thickness)

            return empty_frame

        # Track camera_id for fallback if input was int
        camera_id = camera if isinstance(camera, int) else camera.camera_id

        # Resolve camera instance if camera id input
        if isinstance(camera, int):
            camera = self.cameras.get(camera_id, None)

        # If no camera was found, create an empty frame
        if camera is None:
            return create_unavailable_feed_frame(camera_id, "Unknown")

        # Return cameras latest frame with overlay otherwise an empty frame
        if camera.frame is not None:
            return cv2.resize(camera.frame, (frame_w, frame_h))
        else:
            return create_unavailable_feed_frame(camera.camera_id, camera.camera_name)


class HeadlessCameraManager:
    def __init__(self, cameras):
        self.cameras = {
            camera_id: SecurityCamera(camera_id, camera_name)
            for camera_id, camera_name in cameras
        }
        self.threads = []

    def start(self):
        """Start all cameras in background threads"""
        for _, camera in self.cameras.items():
            t = threading.Thread(target=camera.start, kwargs={'show_window': False}, daemon=True)
            t.start()
            self.threads.append(t)

    def stop(self):
        """Stop all cameras"""
        for camera, thread in zip(self.cameras.values(), self.threads):
            camera.stop()
            thread.join(timeout=5)

    def get_camera_frame(self, camera_id: int):
        """Get latest frame from a camera"""
        camera = self.cameras.get(camera_id, None)
        if camera is None:
            return None
        return camera.frame.copy() if camera.frame is not None else None


if __name__ == '__main__':
    cam = SecurityCameraSystem([
        (0, "Primary"),
        # (1, "Foo"),
        # (3, "Bar"),
    ])
    cam.start("Our house do do do in the middle of the Street")
