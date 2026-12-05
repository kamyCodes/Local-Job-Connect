import os
import sys
import pytest

# Add backend directory to sys.path so modules like 'extensions' can be found
base_dir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from app import create_app
from extensions import db
from models import User

@pytest.fixture
def app():
    """Create and configure a new app instance for each test."""
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    app = create_app()
    app.config.update({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"
    })

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

@pytest.fixture
def client(app):
    """A test client for the app."""
    return app.test_client()

@pytest.fixture
def runner(app):
    """A test runner for the app's click commands."""
    return app.test_cli_runner()

@pytest.fixture
def test_user(app):
    """Create a default test user."""
    with app.app_context():
        user = User(
            email='test@example.com',
            role='job_seeker',
            full_name='Test User',
            city='Test City',
            state='Test State',
            zip_code=12345
        )
        user.set_password('password123')
        db.session.add(user)
        db.session.commit()
        
        # Detach the object so it can be queried or merged in other contexts safely
        db.session.refresh(user)
        return user
