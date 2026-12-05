"""One-off schema bootstrap: creates every table defined in backend/models.py.

Runs against whatever DATABASE_URL is set (Neon/Postgres in production, the local
SQLite file when it is unset). Safe to run more than once.

Exits with status 0 only when the tables all exist; any failure exits with 1.
The database URL, credentials, host and database name are never printed.

Usage:
    DATABASE_URL="postgresql://..." python create_tables.py
"""

import os
import re
import sys

base_dir = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, base_dir)
sys.path.insert(0, os.path.join(base_dir, 'backend'))

from sqlalchemy import inspect  # noqa: E402
from sqlalchemy.engine.url import make_url  # noqa: E402

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402


def _safe_error(exc):
    """Describe an exception without leaking the database URL or credentials."""
    message = '{}: {}'.format(type(exc).__name__, exc)
    database_url = (os.getenv('DATABASE_URL') or '').strip()

    if database_url:
        message = message.replace(database_url, '<database url redacted>')
        try:
            url = make_url(database_url)
        except Exception:  # noqa: BLE001 - unparsable URLs still get redacted below
            url = None
        if url is not None:
            for part in (url.host, url.username, url.password, url.database):
                if part:
                    message = message.replace(str(part), '<redacted>')

    # Redact "user:password@" credentials that can appear inside driver errors.
    message = re.sub(r'://[^/\s@]+@', '://***@', message)
    return message


def main():
    app = create_app()

    with app.app_context():
        expected_tables = sorted(db.metadata.tables.keys())

        try:
            db.create_all()
            existing_tables = sorted(inspect(db.engine).get_table_names())
        except Exception as exc:  # noqa: BLE001 - report and fail loudly
            print(
                'Database initialization failed: {}'.format(_safe_error(exc)),
                file=sys.stderr,
            )
            return 1

        print('Tables in database:')
        for table_name in existing_tables:
            print('  - {}'.format(table_name))

        missing_tables = [name for name in expected_tables if name not in existing_tables]
        if missing_tables:
            print(
                'Missing tables: {}'.format(', '.join(missing_tables)),
                file=sys.stderr,
            )
            return 1

        print(
            'Schema verification passed: all {} model table(s) are present.'.format(
                len(expected_tables)
            )
        )
        return 0


if __name__ == '__main__':
    sys.exit(main())
