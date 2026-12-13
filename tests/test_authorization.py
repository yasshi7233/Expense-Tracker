import re
from decimal import Decimal
import pytest
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Transaction, User


def test_data_isolation_and_resource_authorization(client, user_a, user_b):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)
    res = client.post('/transactions/add', data={
        'date': '2026-10-15',
        'type': 'expense',
        'category': 'Food',
        'amount': '450.00',
        'note': 'Private dinner',
    }, follow_redirects=True)
    assert res.status_code == 200

    txn_a = Transaction.query.filter_by(user_id=user_a.id).first()
    assert txn_a is not None
    assert txn_a.amount == Decimal('450.00')

    client.post('/auth/logout', follow_redirects=True)
    client.post('/auth/login', data={'email': user_b.email, 'password': 'Password123!'}, follow_redirects=True)

    # User B cannot list, edit (403), or delete (403) User A's transaction
    list_res = client.get('/transactions/')
    assert b'Private dinner' not in list_res.data

    assert client.post(f'/transactions/edit/{txn_a.id}', data={
        'date': '2026-10-15',
        'type': 'expense',
        'category': 'Food',
        'amount': '999.00',
        'note': 'Tampered',
    }).status_code == 403
    assert client.post(f'/transactions/delete/{txn_a.id}').status_code == 403

    # Nonexistent records return 404; GET delete returns 405
    assert client.get('/transactions/edit/999999').status_code == 404
    assert client.post('/transactions/delete/999999').status_code == 404
    assert client.get(f'/transactions/delete/{txn_a.id}').status_code == 405

    refreshed = db.session.get(Transaction, txn_a.id)
    assert refreshed.note == 'Private dinner'
    assert refreshed.amount == Decimal('450.00')


def test_legacy_claim_removed_and_ownership_enforced(client, user_a):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)
    assert client.get('/transactions/claim-legacy').status_code == 404
    assert client.post('/transactions/claim-legacy').status_code == 404

    # NULL user_id and nonexistent FK user_id are rejected at the database layer
    for bad_user_id in (None, 999999):
        db.session.add(Transaction(
            user_id=bad_user_id,
            date='2026-10-20',
            type='expense',
            category='Other',
            amount=Decimal('10.00'),
            note='Invalid owner',
        ))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

    # Valid owner succeeds and cascades on user deletion
    owned_txn = Transaction(
        user_id=user_a.id,
        date='2026-10-20',
        type='expense',
        category='Other',
        amount=Decimal('10.00'),
        note='Owned txn',
    )
    db.session.add(owned_txn)
    db.session.commit()
    txn_id = owned_txn.id

    db.session.delete(db.session.get(User, user_a.id))
    db.session.commit()
    assert db.session.get(Transaction, txn_id) is None


def test_csrf_protection_enforced_when_enabled(app, client, user_a, monkeypatch):
    monkeypatch.setitem(app.config, 'WTF_CSRF_ENABLED', True)

    assert client.post('/auth/login', data={
        'email': user_a.email,
        'password': 'Password123!',
    }).status_code == 400

    assert client.post('/auth/login', data={
        'email': user_a.email,
        'password': 'Password123!',
        'csrf_token': 'invalid-token',
    }).status_code == 400

    login_page = client.get('/auth/login')
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', login_page.data.decode('utf-8'))
    assert match is not None

    res_ok = client.post('/auth/login', data={
        'email': user_a.email,
        'password': 'Password123!',
        'csrf_token': match.group(1),
    }, follow_redirects=True)
    assert res_ok.status_code == 200
    assert b'Welcome back' in res_ok.data

    assert client.post('/transactions/add', data={
        'date': '2026-10-20',
        'type': 'expense',
        'category': 'Food',
        'amount': '10.00',
        'note': 'No CSRF',
    }).status_code == 400

    assert client.post('/auth/logout').status_code == 400
