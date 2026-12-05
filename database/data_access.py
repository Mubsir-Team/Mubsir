"""Shared database engine and role checks. The SQL of each page is in that page's own data access file."""
import os
from pathlib import Path
from flask import g, has_request_context, session
from dotenv import load_dotenv
from sqlalchemy import create_engine, URL, text
from sqlalchemy.exc import (
    DBAPIError,
    DisconnectionError,
    InterfaceError,
    OperationalError,
    TimeoutError as SQLAlchemyTimeoutError,
)


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

DB_SSL_ROOT_CERT = os.getenv("DB_SSL_ROOT_CERT", "/etc/ssl/certs/mubsir-db-ca.crt")

DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME"),
)


engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=5,
    max_overflow=10,
    pool_timeout=5,
    # Without connect_timeout psycopg waits up to 130 s for an unreachable
    # server, and every page (the route checks the role) hangs that long.
    connect_args={
        "connect_timeout": 3,
        "sslmode": "verify-full",
        "sslrootcert": DB_SSL_ROOT_CERT,
        "options": "-c statement_timeout=15000",
    },
)

# A separate, tiny pool keeps the health check independent from page-query
# traffic. Short connection/statement timeouts let the UI report outages fast.
health_engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=30,
    pool_size=1,
    max_overflow=0,
    pool_timeout=1,
    connect_args={
        "connect_timeout": 2,
        "sslmode": "verify-full",
        "sslrootcert": DB_SSL_ROOT_CERT,
        "options": "-c statement_timeout=2000",
    },
)


def check_database_connection():
    """Return True when PostgreSQL answers SELECT 1, False on connection failure.

    A pool checkout timeout returns None: it indicates local connection-pool
    pressure, not proof that PostgreSQL itself is offline.
    """
    try:
        with health_engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyTimeoutError:
        return None
    except (OperationalError, InterfaceError, DisconnectionError, DBAPIError):
        return False

# The same connections without BEGIN and COMMIT/ROLLBACK around each statement. The
# database is on another host, so every one of them is a round trip. Only for a
# single statement; several statements that belong together use engine.begin().
autocommit_engine = engine.execution_options(isolation_level="AUTOCOMMIT")


def get_current_role():
    """The signed-in user's role, read from the database once per request.

    Every request (page load or callback) still checks the database, so a
    deactivated account or changed role takes effect on the very next request.
    Within one request the answer is reused: a callback that calls, for example,
    add_insider() and then reloads the list no longer queries the role twice.
    """
    user_id = session.get("user_id")

    if not session.get("logged_in") or user_id is None:
        return None

    if not has_request_context():
        return _query_role(user_id)

    cached = getattr(g, "_mubsir_role", None)
    if cached is not None and cached[0] == user_id:
        return cached[1]

    role = _query_role(user_id)
    g._mubsir_role = (user_id, role)
    return role


def _query_role(user_id):
    query = text("""
        SELECT role
        FROM "system users auth"
        WHERE id = :user_id
          AND is_active = 1
          AND status = 'Active'
    """)

    with autocommit_engine.connect() as conn:
        return conn.execute(
            query,
            {"user_id": user_id}
        ).scalar_one_or_none()


def is_admin():
    return get_current_role() == "Administrator"


def is_analyst():
    return get_current_role() == "Security Analyst"
