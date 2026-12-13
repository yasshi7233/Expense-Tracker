from decimal import Decimal
from app.extensions import db
from app.models import Transaction


def test_transactions_crud_and_monetary_precision(client, user_a):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)

    # Create income and minimum-precision expense (0.01)
    res_inc = client.post('/transactions/add', data={
        'date': '2026-10-01',
        'type': 'income',
        'category': 'Salary',
        'amount': '15000.00',
        'note': 'Test Stipend',
    }, follow_redirects=True)
    assert res_inc.status_code == 200
    assert b'Test Stipend' in res_inc.data

    res_min = client.post('/transactions/add', data={
        'date': '2026-10-02',
        'type': 'expense',
        'category': 'Other',
        'amount': '0.01',
        'note': 'One paisa',
    }, follow_redirects=True)
    assert res_min.status_code == 200
    min_txn = Transaction.query.filter_by(user_id=user_a.id, note='One paisa').first()
    assert min_txn is not None
    assert min_txn.amount == Decimal('0.01')

    # Edit GET retains two decimal places and POST updates exact Decimal
    res_get_edit = client.get(f'/transactions/edit/{min_txn.id}')
    assert res_get_edit.status_code == 200
    assert b'0.01' in res_get_edit.data

    res_edit = client.post(f'/transactions/edit/{min_txn.id}', data={
        'date': '2026-10-04',
        'type': 'expense',
        'category': 'Food',
        'amount': '250.35',
        'note': 'Snacks and juice',
    }, follow_redirects=True)
    assert res_edit.status_code == 200
    db.session.refresh(min_txn)
    assert min_txn.amount == Decimal('250.35')
    assert min_txn.note == 'Snacks and juice'

    # Delete removes record
    res_del = client.post(f'/transactions/delete/{min_txn.id}', follow_redirects=True)
    assert res_del.status_code == 200
    assert db.session.get(Transaction, min_txn.id) is None


def test_csv_export_security_precision_and_isolation(client, user_a, user_b):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)
    client.post('/transactions/add', data={
        'date': '2026-10-03',
        'type': 'expense',
        'category': 'Other',
        'amount': '750.50',
        'note': '=1+2',
    }, follow_redirects=True)

    res_a = client.get('/transactions/export')
    assert res_a.status_code == 200
    assert res_a.headers['Content-Type'].startswith('text/csv')
    csv_a = res_a.data.decode('utf-8')
    assert 'ID,Date,Type,Category,Amount,Note' in csv_a
    assert "'=1+2" in csv_a
    assert '750.50' in csv_a

    # User B's export must not include User A's data
    client.post('/auth/logout', follow_redirects=True)
    client.post('/auth/login', data={'email': user_b.email, 'password': 'Password123!'}, follow_redirects=True)
    res_b = client.get('/transactions/export')
    assert res_b.status_code == 200
    csv_b = res_b.data.decode('utf-8')
    assert "'=1+2" not in csv_b
    assert '750.50' not in csv_b


def test_transactions_search_sort_and_pagination(client, user_a):
    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)
    for i in range(18):
        db.session.add(Transaction(
            user_id=user_a.id,
            date=f'2026-10-{i + 1:02d}',
            type='expense' if i % 2 == 0 else 'income',
            category='Food' if i % 2 == 0 else 'Salary',
            amount=Decimal(f'{10 + i}.50'),
            note=f'Item {i}',
        ))
    db.session.commit()

    p1 = client.get('/transactions/?page=1')
    p2 = client.get('/transactions/?page=2')
    assert p1.status_code == 200 and p2.status_code == 200
    assert b'Item 17' in p1.data
    assert b'Item 0' in p2.data

    res_search = client.get('/transactions/?q=Item+5&type=income&category=Salary&sort=amount&order=asc')
    assert res_search.status_code == 200
    assert b'Item 5' in res_search.data
    assert b'Item 4' not in res_search.data
