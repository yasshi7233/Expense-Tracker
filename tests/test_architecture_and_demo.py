"""Tests for application factory, static asset serving, demo seeder, and production config."""

import pytest
from app import create_app
from app.extensions import db
from app.models import User, Transaction
import demo_seed


def test_app_factory_blueprints_and_static_assets():
    """Verify application factory registers only the 4 core blueprints and serves app/static assets."""
    test_app = create_app('testing')
    assert test_app is not None
    assert test_app.testing is True

    registered_blueprints = set(test_app.blueprints.keys())
    assert registered_blueprints == {'auth', 'dashboard', 'transactions', 'reports'}

    client = test_app.test_client()
    for asset in ('/static/style.css', '/static/app.js', '/static/vendor/bootstrap.min.css'):
        res = client.get(asset)
        assert res.status_code == 200
        res.close()


def test_demo_seeder_lifecycle_and_production_guard(app, monkeypatch):
    """Verify demo seeder creates deterministic 4-month data, is idempotent, and blocks production."""
    with app.app_context():
        res = demo_seed.seed_demo_data(app=app)
        assert res['success'] is True
        assert res['user_created'] is True
        assert res['transactions_created'] >= 35

        demo_user = User.query.filter_by(email=demo_seed.DEMO_EMAIL).first()
        assert demo_user is not None
        assert demo_user.check_password(demo_seed.DEMO_PASSWORD)

        txns = Transaction.query.filter_by(user_id=demo_user.id).all()
        assert len(txns) >= 35
        assert len({t.date[:7] for t in txns}) >= 4

        # Second run preserves existing custom password and avoids duplicate transactions
        initial_count = Transaction.query.count()
        demo_user.set_password('CustomPassword999!')
        db.session.commit()

        res2 = demo_seed.seed_demo_data(app=app)
        assert res2['transactions_created'] == 0
        assert res2['user_created'] is False
        assert Transaction.query.count() == initial_count
        assert User.query.filter_by(email=demo_seed.DEMO_EMAIL).first().check_password('CustomPassword999!')

    # Production environment must block demo seeding
    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pass@localhost:5432/proddb')
    monkeypatch.setenv('SECRET_KEY', 'test-production-secret-key-32-chars-long!')
    prod_app = create_app('production')
    with pytest.raises(RuntimeError, match='Refused to seed'):
        demo_seed.seed_demo_data(app=prod_app)


def test_production_config_validation_and_url_normalization(monkeypatch):
    """Verify PostgreSQL URL normalization and fail-fast checks for DATABASE_URL and SECRET_KEY."""
    monkeypatch.setenv('DATABASE_URL', 'postgres://user:pass@render-db-host:5432/mydb')
    monkeypatch.setenv('SECRET_KEY', 'render-generated-secret-key-production-ready')
    prod_app = create_app('production')
    assert prod_app.config['SQLALCHEMY_DATABASE_URI'] == 'postgresql+psycopg2://user:pass@render-db-host:5432/mydb'
    assert prod_app.config['DEBUG'] is False
    assert prod_app.config['SESSION_COOKIE_SECURE'] is True

    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pass@render-db-host:5432/mydb')
    prod_app2 = create_app('production')
    assert prod_app2.config['SQLALCHEMY_DATABASE_URI'] == 'postgresql+psycopg2://user:pass@render-db-host:5432/mydb'

    monkeypatch.delenv('DATABASE_URL', raising=False)
    with pytest.raises(ValueError, match='DATABASE_URL environment variable is required'):
        create_app('production')

    monkeypatch.setenv('DATABASE_URL', 'postgresql://user:pass@render-db-host:5432/mydb')
    monkeypatch.setenv('SECRET_KEY', 'dev-insecure-secret-key-change-in-production')
    with pytest.raises(ValueError, match='SECRET_KEY environment variable is required'):
        create_app('production')

    monkeypatch.delenv('SECRET_KEY', raising=False)
    with pytest.raises(ValueError, match='SECRET_KEY environment variable is required'):
        create_app('production')
