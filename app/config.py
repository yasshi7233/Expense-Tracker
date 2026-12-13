import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

basedir = Path(__file__).resolve().parent.parent
load_dotenv(basedir / '.env')

INSECURE_DEV_SECRET = 'dev-insecure-secret-key-change-in-production'


def normalize_database_url(url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith('postgres://'):
        return url.replace('postgres://', 'postgresql+psycopg2://', 1)
    if url.startswith('postgresql://'):
        return url.replace('postgresql://', 'postgresql+psycopg2://', 1)
    return url


def require_postgresql_url(raw_url: str | None, env_var: str) -> str:
    normalized = normalize_database_url(raw_url.strip() if raw_url else None)
    if not normalized or not normalized.startswith('postgresql+psycopg2://'):
        raise ValueError(
            f'CRITICAL CONFIGURATION ERROR: {env_var} environment variable is required '
            'and must be a valid PostgreSQL connection string.'
        )
    return normalized


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', INSECURE_DEV_SECRET)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get('DATABASE_URL'))

    # Cookie & session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() in ('true', '1')
    WTF_CSRF_ENABLED = True

    @classmethod
    def init_app(cls, app):
        pass


class DevelopmentConfig(Config):
    DEBUG = True

    @classmethod
    def init_app(cls, app):
        app.config['SQLALCHEMY_DATABASE_URI'] = require_postgresql_url(
            os.environ.get('DATABASE_URL'), 'DATABASE_URL'
        )


class TestingConfig(Config):
    TESTING = True
    DEBUG = True
    WTF_CSRF_ENABLED = False
    SERVER_NAME = 'localhost.localdomain'

    @classmethod
    def init_app(cls, app):
        test_uri = require_postgresql_url(os.environ.get('TEST_DATABASE_URL'), 'TEST_DATABASE_URL')
        test_parsed = make_url(test_uri)

        if test_parsed.host not in ('localhost', '127.0.0.1', '::1'):
            raise ValueError(
                'CRITICAL CONFIGURATION ERROR: TEST_DATABASE_URL must point to a local PostgreSQL instance.'
            )
        if 'test' not in (test_parsed.database or '').lower():
            raise ValueError(
                'CRITICAL CONFIGURATION ERROR: TEST_DATABASE_URL must target a dedicated test database.'
            )

        dev_raw = os.environ.get('DATABASE_URL')
        if dev_raw:
            dev_parsed = make_url(normalize_database_url(dev_raw))
            if (
                test_uri == str(dev_parsed)
                or (test_parsed.host, test_parsed.port, test_parsed.database)
                == (dev_parsed.host, dev_parsed.port, dev_parsed.database)
            ):
                raise ValueError(
                    'CRITICAL CONFIGURATION ERROR: TEST_DATABASE_URL must be isolated from DATABASE_URL.'
                )

        app.config['SQLALCHEMY_DATABASE_URI'] = test_uri


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True

    @classmethod
    def init_app(cls, app):
        if app.config.get('TESTING'):
            return
        app.config['SQLALCHEMY_DATABASE_URI'] = require_postgresql_url(
            os.environ.get('DATABASE_URL'), 'DATABASE_URL'
        )

        secret_key = os.environ.get('SECRET_KEY')
        if not secret_key or secret_key == INSECURE_DEV_SECRET:
            raise ValueError(
                'CRITICAL CONFIGURATION ERROR: A secure SECRET_KEY environment variable is required in production mode.'
            )
        app.config['SECRET_KEY'] = secret_key


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig,
}
