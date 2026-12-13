from decimal import Decimal
import pytest
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import Transaction


def test_transaction_validation_and_db_constraints(client, user_a):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)

    for bad_amount in ('-50.00', '0'):
        res = client.post('/transactions/add', data={
            'date': '2026-10-01',
            'type': 'expense',
            'category': 'Food',
            'amount': bad_amount,
            'note': 'Bad amount',
        }, follow_redirects=True)
        assert res.status_code == 200
        assert b'Amount must be greater than zero.' in res.data

    res_bad_type = client.post('/transactions/add', data={
        'date': '2026-10-01',
        'type': 'transfer',
        'category': 'Food',
        'amount': '10.00',
        'note': 'Invalid type',
    }, follow_redirects=True)
    assert res_bad_type.status_code == 200
    assert b'Not a valid choice' in res_bad_type.data

    # Database-level CheckConstraints reject non-positive amount and invalid type
    for bad_txn in (
        Transaction(user_id=user_a.id, date='2026-10-01', type='expense', category='Food', amount=Decimal('0.00'), note='Zero DB'),
        Transaction(user_id=user_a.id, date='2026-10-01', type='transfer', category='Food', amount=Decimal('10.00'), note='Type DB'),
    ):
        db.session.add(bad_txn)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()
