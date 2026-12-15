import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-myventory-change-me")
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}".format(
            user=os.getenv("DB_USERNAME", "myventory"),
            password=os.getenv("DB_PASSWORD", "myventory"),
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=os.getenv("DB_PORT", "5432"),
            name=os.getenv("DB_DATABASE", "myventory"),
        ),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_SECURE", False)
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7

    WTF_CSRF_TIME_LIMIT = None
    WTF_CSRF_SSL_STRICT = False

    BCRYPT_ROUNDS = int(os.getenv("BCRYPT_ROUNDS", "12"))
    ML_API_URL = os.getenv("ML_API_URL", "http://api:8000/api/v1")
    ML_TIMEOUT = int(os.getenv("ML_TIMEOUT", "10"))

    FCM_ENABLED = _env_bool("FCM_ENABLED", True)
    FCM_PROJECT_ID = os.getenv("FCM_PROJECT_ID", "myventory-27734")
    FCM_CREDENTIALS = os.getenv("FCM_CREDENTIALS", "")
    FCM_CREDENTIALS_JSON = os.getenv("FCM_CREDENTIALS_JSON", "")
    FCM_TIMEOUT = int(os.getenv("FCM_TIMEOUT", "10"))
    FCM_MAX_WORKERS = int(os.getenv("FCM_MAX_WORKERS", "8"))

    MYVENTORY_ADMIN_NAME = os.getenv("MYVENTORY_ADMIN_NAME", "Admin MyVentory")
    MYVENTORY_ADMIN_EMAIL = os.getenv("MYVENTORY_ADMIN_EMAIL", "admin@myventory.com")
    MYVENTORY_ADMIN_PASSWORD = os.getenv("MYVENTORY_ADMIN_PASSWORD", "123ventory")

    SEED_CSV = os.getenv("MYVENTORY_SEED_CSV", "../ML/data/Transactions.csv")
    STOCK_CSV = os.getenv("MYVENTORY_STOCK_CSV", "../ML/data/Stock.csv")
    ITEM_MASTER_CSV = os.getenv("MYVENTORY_ITEM_MASTER_CSV", "../ML/data/ItemMaster.csv")

    @staticmethod
    def resolve(path: str) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            return candidate
        return (BASE_DIR / candidate).resolve()
