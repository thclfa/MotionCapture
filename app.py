import os
import cv2
import base64
import logging

from typing import List, Tuple
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, current_user, logout_user
from flask_socketio import SocketIO, emit, disconnect
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

from camera import HeadlessCameraManager

load_dotenv()
log = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# SSL
SSL_CERT_FILE = os.getenv('SSL_CERT_FILE', 'cert.pem')
SSL_KEY_FILE = os.getenv('SSL_KEY_FILE', 'key.pem')

# Camera
camera_manager = None


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            next_page = request.args.get('next')

            return redirect(next_page or url_for('index'))
        flash('Invalid username of password')
    
    return render_template('login.html')


@app.route("/")
@login_required
def index():
    return render_template('index.html')


@socketio.on('connect')
def on_connect():
    if not current_user.is_authenticated:
            return False

    log.info(f"Client connected: {request.sid}")


def stream_camera():
    global camera_manager
    print("Camera stream started")

    while True:
        if camera_manager is None:
            socketio.sleep(0.5)
            continue

        frame = camera_manager.get_camera_frame(0)
        if frame is None:
            socketio.sleep(0.05)
            continue
        
        frame = cv2.resize(frame, (800, 600))

        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        jpg_as_text = base64.b64encode(buffer).decode('utf-8')

        socketio.emit('frame', {'image': jpg_as_text})
        socketio.sleep(0.033)

def start_cameras(cameras: List[Tuple[int, str]]):
    global camera_manager
    camera_manager = HeadlessCameraManager(cameras)
    camera_manager.start()
    log.info("Camera system started")


if __name__ == '__main__':
    # Logger
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%H:%M:%S'
    )
    
    socketio.start_background_task(start_cameras, [(0, "Primary Camera")])
    socketio.start_background_task(stream_camera)

    # Run with SSL
    socketio.run(
        app,
        host=os.getenv('HOST_NAME', '127.0.0.1'),
        port=int(os.getenv('HOST_PORT', 8443)),
        debug=os.getenv('DEBUG', True),
        use_reloader=False,
        # ssl_context=(SSL_CERT_FILE, SSL_KEY_FILE),
    )