import os 

from app import app, db, User
from dotenv import load_dotenv

if __name__ == '__main__':
    load_dotenv()

    with app.app_context():
        db.create_all()

        username = os.getenv('ADMIN_USERNAME', 'admin')
        password = os.getenv('ADMIN_PASSWORD', 'password123')

        # Create an admin user
        if not User.query.filter_by(username=username).first():
            admin = User(username=username)
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            print("Admin user created")