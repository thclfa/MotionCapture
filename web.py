from gevent import monkey
monkey.patch_all(thread=False)  # Don't patch threading - camera uses real threads

import hashlib
import json
import os
import socket
import ssl
import uuid
import cv2
import time
from datetime import datetime

from bottle import Bottle, template, request, abort, Response
from dotenv import load_dotenv
from gevent.pywsgi import WSGIServer
from gevent import spawn, sleep
from geventwebsocket import WebSocketError
from geventwebsocket.handler import WebSocketHandler
from security_system import HeadlessCameraManager

load_dotenv()


class WebServer:
    def __init__(self):
        self.app = Bottle()
        self.sessions = {}
        self.camera_system = None
        self.server = None
        self.running = False

        # Config
        self.host = os.getenv('BOTTLE_IP_ADDRESS', self._get_local_ip())
        self.port = int(os.getenv('BOTTLE_PORT', 8443 if self._use_https() else 8080))
        self.use_https = self._use_https()
        self.ssl_cert = os.getenv('SSL_CERT_FILE', None)
        self.ssl_key = os.getenv('SSL_KEY_FILE', None)

        # Setup routes
        self._setup_routes()

    def _get_local_ip(self):
        try:
            hostname = socket.gethostname()
            return socket.gethostbyname(hostname)
        except Exception:
            return "localhost"

    def _use_https(self):
        return bool(int(os.getenv('BOTTLE_USE_HTTPS', 1)))

    def _setup_routes(self):
        @self.app.route('/', method='GET')
        def home():
            csrf_token = uuid.uuid4()
            return template('home', csrf_token=csrf_token)

        @self.app.route('/websocket')
        def handle_websocket():
            wsgi_socket = request.environ.get('wsgi.websocket')
            ip_address = request.environ.get('REMOTE_ADDR')

            if not wsgi_socket:
                abort(404)

            self.sessions[wsgi_socket] = ip_address
            print(f"[WS] Client connected: {ip_address}")

            try:
                while self.running:
                    raw_message = wsgi_socket.receive()
                    if raw_message is None:
                        break

                    if isinstance(raw_message, str):
                        message = json.dumps({
                            'type': 'text',
                            'username': ip_address,
                            'message': raw_message,
                            'timestamp': int(datetime.now().timestamp()),
                        })
                        for sock in list(self.sessions.keys()):
                            try:
                                sock.send(message)
                            except WebSocketError:
                                self.sessions.pop(sock, None)
            except WebSocketError:
                pass
            finally:
                self.sessions.pop(wsgi_socket, None)
                print(f"[WS] Client disconnected: {ip_address}")

    def _broadcast_frames(self):
        """Greenlet that broadcasts camera frames to all WebSocket clients"""
        print("[Broadcast] Starting frame broadcast...")

        while self.running:
            if not self.camera_system:
                sleep(0.5)
                continue

            if not self.sessions:
                sleep(0.1)
                continue

            frame = self.camera_system.get_camera_frame(0)
            if frame is None:
                sleep(0.05)
                continue

            ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if not ret:
                sleep(0.05)
                continue

            frame_bytes = buffer.tobytes()

            for sock in list(self.sessions.keys()):
                try:
                    sock.send(frame_bytes)
                except WebSocketError:
                    self.sessions.pop(sock, None)

            sleep(0.033)  # ~30 FPS

        print("[Broadcast] Stopped.")

    def start(self):
        self.running = True

        # Start camera system
        print("Initializing camera system...")
        self.camera_system = HeadlessCameraManager([(0, "Primary")])
        self.camera_system.start()
        sleep(2)  # Give camera time to initialize

        # Start frame broadcast greenlet
        spawn(self._broadcast_frames)

        # Setup server
        protocol = "https" if self.use_https else "http"
        print(f"Starting Server at {protocol}://{self.host}:{self.port}")

        if self.use_https and self.ssl_cert and self.ssl_key:
            ssl_context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
            ssl_context.load_cert_chain(certfile=self.ssl_cert, keyfile=self.ssl_key)
            self.server = WSGIServer(
                (self.host, self.port),
                self.app,
                handler_class=WebSocketHandler,
                ssl_context=ssl_context
            )
        else:
            self.server = WSGIServer(
                (self.host, self.port),
                self.app,
                handler_class=WebSocketHandler
            )

        try:
            self.server.serve_forever()
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        print("\nShutting down...")
        self.running = False

        if self.server:
            self.server.stop()

        if self.camera_system:
            self.camera_system.stop()

        print("Shutdown complete.")


if __name__ == '__main__':
    server = WebServer()
    try:
        server.start()
    except KeyboardInterrupt:
        pass  # Already handled in server.start()
