import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "mysecretkey")

    MYSQLHOST = os.getenv("MYSQLHOST", "localhost")
    MYSQLPORT = os.getenv("MYSQLPORT", "3306")
    MYSQLUSER = os.getenv("MYSQLUSER", "root")
    MYSQLPASSWORD = os.getenv("MYSQLPASSWORD", "LZZxAOMouTKwIcQGjPOdgdYegQYPtepg")
    MYSQLDATABASE = os.getenv("MYSQLDATABASE", "fabrix_shop_manager")

    _db_url = os.getenv("DATABASE_URL")
    if not _db_url:
        _db_url = f"mysql+pymysql://{MYSQLUSER}:{MYSQLPASSWORD}@{MYSQLHOST}:{MYSQLPORT}/{MYSQLDATABASE}"

    # Verify connection for MySQL configurations, falling back to SQLite if offline
    if _db_url.startswith("mysql"):
        import socket
        from urllib.parse import urlparse
        try:
            # We need to clean netloc for parsing since mysql+pymysql is a custom scheme
            # Replace custom scheme temporarily for standard urlparse
            std_url = _db_url.replace("mysql+pymysql://", "http://")
            parsed = urlparse(std_url)
            hostname = parsed.hostname
            port = parsed.port or 3306
            if hostname:
                with socket.create_connection((hostname, port), timeout=1.0):
                    pass
        except Exception:
            _db_url = "sqlite:///fabrix.db"

    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT = int(os.getenv("PORT", os.getenv("APP_PORT", 5000)))
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", f"http://localhost:{APP_PORT}")

    SOCKETIO_CORS_ALLOWED_ORIGINS = os.getenv("SOCKETIO_CORS_ALLOWED_ORIGINS", "*")
    SOCKETIO_PING_TIMEOUT = 20
    SOCKETIO_PING_INTERVAL = 25


def get_config():
    return Config