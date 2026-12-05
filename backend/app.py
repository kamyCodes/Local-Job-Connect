import os

from flask import Flask, flash, redirect, request, url_for
from dotenv import load_dotenv
from sqlalchemy.pool import NullPool
from extensions import db, login_manager, cache
from models import User
from cloud_storage import init_cloudinary
from routes.auth import auth_bp
from routes.seeker import seeker_bp
from routes.employer import employer_bp
from routes.main import main_bp
from routes.chat import chat_bp

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


def load_environment():
    """Load .env files when they exist. A missing .env is fine (e.g. on Vercel)."""
    for env_path in (os.path.join(BASE_DIR, '.env'), os.path.join(BASE_DIR, 'backend', '.env')):
        try:
            if os.path.exists(env_path):
                load_dotenv(env_path)
        except OSError:
            continue


def is_local_debug_enabled():
    """Debug is on for local runs only, never on Vercel."""
    if os.getenv('VERCEL'):
        return False
    return os.getenv('FLASK_DEBUG', '1').strip().lower() not in ('0', 'false', 'no')


def database_uri():
    """Resolve the database URL: Neon/Postgres from env, SQLite as local fallback."""
    database_url = (os.getenv('DATABASE_URL') or '').strip()

    if not database_url or 'host:port/database' in database_url:
        return 'sqlite:///local_job_connect.db'

    # SQLAlchemy 2 rejects the legacy "postgres://" scheme used by some providers.
    if database_url.startswith('postgres://'):
        database_url = 'postgresql://' + database_url[len('postgres://'):]

    # Force the psycopg2 dialect: SQLAlchemy otherwise defaults to psycopg (v3),
    # but only psycopg2-binary is installed on Vercel. Handles "postgresql" and
    # "postgresql+<driver>"; the result still starts with "postgresql", so the
    # sslmode append below and the NullPool check in create_app() keep working.
    scheme, separator, rest = database_url.partition('://')
    if separator and scheme.startswith('postgresql'):
        database_url = 'postgresql+psycopg2://' + rest

    if database_url.startswith('postgresql') and 'sslmode=' not in database_url:
        database_url += ('&' if '?' in database_url else '?') + 'sslmode=require'

    return database_url


def media_url(path, kind='logos'):
    """Resolve a stored upload reference to a browsable URL.

    Cloudinary secure_url values are returned unchanged; legacy local filenames
    fall back to the static uploads folder.
    """
    if not path:
        return ''
    if str(path).startswith(('http://', 'https://')):
        return path
    return url_for('static', filename='uploads/{}/{}'.format(kind, path))


def create_app():
    load_environment()
    frontend_templates = os.path.join(BASE_DIR, 'frontend', 'templates')
    frontend_static = os.path.join(BASE_DIR, 'frontend', 'static')

    app = Flask(__name__, template_folder=frontend_templates, static_folder=frontend_static)

    secret_key = (os.getenv('SECRET_KEY') or '').strip()
    if not secret_key:
        if os.getenv('VERCEL'):
            raise RuntimeError("SECRET_KEY must be set in production")
        secret_key = 'local-job-connect-dev-key'
    app.config['SECRET_KEY'] = secret_key
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
    app.config['DEBUG'] = is_local_debug_enabled()

    # Legacy local upload locations, kept only for rows created before Cloudinary.
    app.config['UPLOAD_FOLDER'] = os.path.join(frontend_static, 'uploads', 'resumes')
    app.config['LOGO_FOLDER'] = os.path.join(frontend_static, 'uploads', 'logos')

    database_url = database_uri()
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url

    # Serverless platforms multiplex many short-lived requests, so avoid pooled
    # connections (Neon also sleeps idle ones). NullPool opens one per checkout.
    if database_url.startswith('postgresql'):
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
            'poolclass': NullPool,
            'pool_pre_ping': True,
        }

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    # Configure and initialize caching (SimpleCache is extremely fast and robust for web workloads)
    app.config['CACHE_TYPE'] = 'SimpleCache'
    app.config['CACHE_DEFAULT_TIMEOUT'] = 300
    cache.init_app(app)

    # Cloudinary is configured from env; uploads report a friendly error when unset.
    init_cloudinary()

    # Configure permanent session lifetime of exactly 10 minutes (600 seconds)
    from datetime import timedelta
    from flask import session
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=10)

    @app.before_request
    def refresh_session_lifetime():
        session.permanent = True
        session.modified = True

    # User loader callback for Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    app.jinja_env.globals['media_url'] = media_url

    @app.errorhandler(413)
    def file_too_large(error):
        flash('File is too large. The maximum size is 4 MB.', 'error')
        return redirect(request.referrer or url_for('main.index'))

    app.register_blueprint(auth_bp)
    app.register_blueprint(seeker_bp)
    app.register_blueprint(employer_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(chat_bp)

    return app


def init_database(app):
    """Create missing tables and apply legacy schema migrations.

    Called explicitly (run.py for local dev, create_tables.py for deployments),
    never at import time.
    """
    with app.app_context():
        try:
            db.create_all()

            # Run automatic schema migrations for location and logo column updates
            from sqlalchemy import inspect
            inspector = inspect(db.engine)

            # Alter 'users' table if columns are missing
            user_columns = [c['name'] for c in inspector.get_columns('users')]
            with db.engine.begin() as conn:
                if 'state' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN state VARCHAR(100)"))
                if 'country' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN country VARCHAR(100)"))
                if 'company_logo' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN company_logo VARCHAR(255)"))
                if 'logo_updated_at' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN logo_updated_at TIMESTAMP"))
                if 'address_updated_at' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN address_updated_at TIMESTAMP"))
                if 'skills' not in user_columns:
                    conn.execute(db.text("ALTER TABLE users ADD COLUMN skills TEXT"))

            # Alter 'job_postings' table if columns are missing
            job_columns = [c['name'] for c in inspector.get_columns('job_postings')]
            with db.engine.begin() as conn:
                if 'state' not in job_columns:
                    conn.execute(db.text("ALTER TABLE job_postings ADD COLUMN state VARCHAR(100)"))
                if 'country' not in job_columns:
                    conn.execute(db.text("ALTER TABLE job_postings ADD COLUMN country VARCHAR(100)"))
                if 'skills_required' not in job_columns:
                    conn.execute(db.text("ALTER TABLE job_postings ADD COLUMN skills_required TEXT"))

            # Safe PostgreSQL migration for zip_code column conversion from VARCHAR to INTEGER (Requirement 3: integer zip code)
            if db.engine.dialect.name == 'postgresql':
                users_cols_raw = inspector.get_columns('users')
                zip_col = next((c for c in users_cols_raw if c['name'] == 'zip_code'), None)
                if zip_col and 'varchar' in str(zip_col['type']).lower():
                    with db.engine.begin() as conn:
                        conn.execute(db.text("ALTER TABLE users ALTER COLUMN zip_code TYPE INTEGER USING (CASE WHEN zip_code ~ '^[0-9]+$' THEN zip_code::integer ELSE NULL END)"))

                jobs_cols_raw = inspector.get_columns('job_postings')
                job_zip_col = next((c for c in jobs_cols_raw if c['name'] == 'zip_code'), None)
                if job_zip_col and 'varchar' in str(job_zip_col['type']).lower():
                    with db.engine.begin() as conn:
                        conn.execute(db.text("ALTER TABLE job_postings ALTER COLUMN zip_code TYPE INTEGER USING (CASE WHEN zip_code ~ '^[0-9]+$' THEN zip_code::integer ELSE 0 END)"))

            print("Database tables and schema migrations initialized successfully!")
        except Exception as e:
            print(f"Database initialization error: {e}")


if __name__ == '__main__':
    app = create_app()
    init_database(app)
    app.run(debug=app.config['DEBUG'], use_reloader=False)
else:
    app = create_app()
