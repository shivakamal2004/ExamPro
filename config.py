
import os


class Config:

    # ==========================================
    # SECURITY KEY
    # ==========================================

    if os.environ.get("APP_ENV") == "production":

        SECRET_KEY = os.environ.get("SECRET_KEY")

        if not SECRET_KEY:
            raise RuntimeError(
                "SECRET_KEY must be configured in production."
            )

    else:

        SECRET_KEY = os.environ.get(
            "SECRET_KEY",
            "exampro-local-development-key"
        )

    # ==========================================
    # DATABASE CONFIGURATION
    # ==========================================

    DATABASE_URL = os.environ.get("DATABASE_URL")

    if DATABASE_URL:

        if DATABASE_URL.startswith("postgres://"):
            DATABASE_URL = DATABASE_URL.replace(
                "postgres://",
                "postgresql+psycopg2://",
                1
            )

        elif DATABASE_URL.startswith("postgresql://"):
            DATABASE_URL = DATABASE_URL.replace(
                "postgresql://",
                "postgresql+psycopg2://",
                1
            )

        SQLALCHEMY_DATABASE_URI = DATABASE_URL

    else:

        SQLALCHEMY_DATABASE_URI = "sqlite:///exampro.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ==========================================
    # SESSION SECURITY
    # ==========================================

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = (
        os.environ.get("APP_ENV") == "production"
    )
