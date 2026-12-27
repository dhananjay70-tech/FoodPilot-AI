"""Pick a PostgreSQL driver that can load on this machine.

DATABASE_URL names psycopg 3, and `psycopg-binary` bundles libpq wherever it
publishes wheels. Windows on ARM64 has none, so there the pure-Python pg8000
driver is used, with the libpq-style URL options translated for it.
"""

import ssl
from importlib.util import find_spec

from sqlalchemy.engine import URL, make_url

_LOCAL_HOSTS = {None, "", "localhost", "127.0.0.1", "::1"}


def _psycopg_available() -> bool:
    try:
        import psycopg  # noqa: F401  (ImportError when libpq is missing)
    except ImportError:
        return False
    return True


def engine_args(database_url: str) -> tuple[URL, dict]:
    """(url, connect_args) for create_engine."""
    url = make_url(database_url)
    if (url.drivername != "postgresql+psycopg" or _psycopg_available()
            or find_spec("pg8000") is None):
        return url, {}
    return _for_pg8000(url)


def _for_pg8000(url: URL) -> tuple[URL, dict]:
    query = dict(url.query)
    mode = query.pop("sslmode", None)
    root_cert = query.pop("sslrootcert", None)
    timeout = query.pop("connect_timeout", None)
    query.pop("channel_binding", None)  # pg8000 negotiates this itself
    application_name = query.pop("application_name", None)
    if query:
        raise ValueError(
            f"DATABASE_URL options not supported by pg8000: {', '.join(sorted(query))}")

    connect_args: dict = {}
    if timeout:
        connect_args["timeout"] = float(timeout)
    if application_name:
        connect_args["application_name"] = application_name
    context = _ssl_context(mode, root_cert, url.host)
    if context is not None:
        connect_args["ssl_context"] = context
    return url.set(drivername="postgresql+pg8000", query={}), connect_args


def _ssl_context(mode: str | None, root_cert: str | None,
                 host: str | None) -> ssl.SSLContext | None:
    """Same checks as libpq: prefer and require encrypt, verify-* also check
    the certificate. A remote server is never contacted without TLS."""
    if mode == "disable" or (mode in (None, "allow", "prefer") and host in _LOCAL_HOSTS):
        return None
    context = ssl.create_default_context(cafile=root_cert)
    if mode == "verify-full":
        return context
    context.check_hostname = False
    if mode != "verify-ca" and not root_cert:
        context.verify_mode = ssl.CERT_NONE
    return context
