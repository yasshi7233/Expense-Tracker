from decimal import Decimal
from app.core.charts import make_pie_chart, make_bar_chart
from app.extensions import db
from app.models import Transaction


def test_dashboard_analytics_and_decimal_precision(client, user_a):
    assert Decimal('0.10') + Decimal('0.20') == Decimal('0.30')

    client.post('/auth/login', data={'email': user_a.email, 'password': 'Password123!'}, follow_redirects=True)

    db.session.add_all([
        Transaction(user_id=user_a.id, date='2026-10-01', type='income', category='Salary', amount=Decimal('0.10'), note='Oct Inc 1'),
        Transaction(user_id=user_a.id, date='2026-10-02', type='income', category='Other', amount=Decimal('0.20'), note='Oct Inc 2'),
        Transaction(user_id=user_a.id, date='2026-10-03', type='expense', category='Food', amount=Decimal('0.10'), note='Oct Exp 1'),
        Transaction(user_id=user_a.id, date='2026-10-04', type='expense', category='Transport', amount=Decimal('0.15'), note='Oct Exp 2'),
        Transaction(user_id=user_a.id, date='2026-09-05', type='income', category='Salary', amount=Decimal('10000.33'), note='Sep Salary'),
        Transaction(user_id=user_a.id, date='2026-09-20', type='expense', category='Rent', amount=Decimal('8000.11'), note='Sep Rent'),
    ])
    db.session.commit()

    # Month filter + exact Decimal sums (0.30 income, 0.25 expense, 0.05 net savings)
    res_oct = client.get('/?month=2026-10')
    assert res_oct.status_code == 200
    assert b'0.30' in res_oct.data
    assert b'0.25' in res_oct.data
    assert b'0.05' in res_oct.data
    assert b'0.30000000000000004' not in res_oct.data
    assert b'data:image/png;base64,' in res_oct.data

    # Custom date range filter
    res_sep = client.get('/?start_date=2026-09-01&end_date=2026-09-30')
    assert res_sep.status_code == 200
    assert b'10000.33' in res_sep.data
    assert b'8000.11' in res_sep.data
    assert b'2000.22' in res_sep.data

    # Reports monthly analytics
    res_rep = client.get('/reports/?month=2026-10')
    assert res_rep.status_code == 200
    assert b'Total Income' in res_rep.data
    assert b'Total Expense' in res_rep.data
    assert b'Net Savings' in res_rep.data
    assert b'0.30' in res_rep.data
    assert b'0.25' in res_rep.data
    assert b'0.05' in res_rep.data

    # Chart generators render cleanly from Decimal inputs
    pie = make_pie_chart(['Food', 'Transport'], [Decimal('0.10'), Decimal('0.15')])
    bar = make_bar_chart(['2026-09', '2026-10'], [Decimal('10000.33'), Decimal('0.30')], [Decimal('8000.11'), Decimal('0.25')])
    assert pie and len(pie) > 50
    assert bar and len(bar) > 50


def test_empty_dashboard_and_reports_render_cleanly(client, user_b):
    client.post('/auth/login', data={'email': user_b.email, 'password': 'Password123!'}, follow_redirects=True)

    res_dash = client.get('/')
    assert res_dash.status_code == 200
    assert b'No expense data recorded' in res_dash.data
    assert b'No transactions recorded yet' in res_dash.data
    assert b'0.00' in res_dash.data

    res_reports = client.get('/reports/')
    assert res_reports.status_code == 200
    assert b'0.00' in res_reports.data
    assert b'0.0%' in res_reports.data
