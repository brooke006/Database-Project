"""Shared local database configuration. Secrets come from environment variables."""

import os
from contextlib import contextmanager

import mysql.connector


def get_db():
    password = os.environ.get("FITTRACK_DB_PASSWORD")
    if not password:
        raise RuntimeError("Set FITTRACK_DB_PASSWORD before connecting to MySQL.")
    return mysql.connector.connect(
        host=os.environ.get("FITTRACK_DB_HOST", "127.0.0.1"),
        port=int(os.environ.get("FITTRACK_DB_PORT", "3306")),
        user=os.environ.get("FITTRACK_DB_USER", "fittrack_app"),
        password=password,
        database=os.environ.get("FITTRACK_DB_NAME", "fittrackdb"),
    )


@contextmanager
def cursor_for(*, write=False):
    db = get_db()
    try:
        cursor = db.cursor()
        try:
            yield cursor
            if write:
                db.commit()
        except Exception:
            if write:
                db.rollback()
            raise
        finally:
            cursor.close()
    finally:
        db.close()
