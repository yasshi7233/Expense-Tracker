import os
import pytest
from sqlalchemy.engine import make_url
from app import create_app
from app.config import normalize_database_url
from app.extensions import db
from app.models import User


def _assert_isolated_test_db(app):
    """Fail safely before destructive test schema operations if DB isolation is not guaranteed."""
    if app.config.get('TESTING') is not True:
        raise RuntimeError('Refusing destructive test setup outside TESTING mode.')

    test_uri = app.config.get('SQLALCHEMY_DATABASE_URI') or ''
    if not test_uri.startswith('postgresql+psycopg2://'):
        raise RuntimeError('Automated tests require a PostgreSQL TEST_DATABASE_URL.')

    parsed = make_url(test_uri)
    if parsed.host not in ('localhost', '127.0.0.1', '::1'):
        raise RuntimeError('Refusing to run destructive test setup on non-local database.')
    if 'test' not in (parsed.database or '').lower():
        raise RuntimeError('Refusing to run destructive test setup on non-test database.')

    dev_raw = os.environ.get('DATABASE_URL')
    if dev_raw:
        dev_parsed = make_url(normalize_database_url(dev_raw))
        if (parsed.host, parsed.port, parsed.database) == (dev_parsed.host, dev_parsed.port, dev_parsed.database):
            raise RuntimeError('Refusing test teardown: TEST_DATABASE_URL matches DATABASE_URL.')


@pytest.fixture
def app():
    app = create_app('testing')
    _assert_isolated_test_db(app)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user_a(app):
    user = User(name='User A', email='user_a@test.com')
    user.set_password('Password123!')
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def user_b(app):
    user = User(name='User B', email='user_b@test.com')
    user.set_password('Password123!')
    db.session.add(user)
    db.session.commit()
    return user
