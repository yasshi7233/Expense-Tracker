from app.models import User


def test_signup_and_duplicate_email_rejected(client, user_a):
    res = client.post('/auth/signup', data={
        'name': 'Test User',
        'email': 'newuser@test.com',
        'password': 'SecurePassword123!',
        'confirm_password': 'SecurePassword123!',
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b'Account created successfully' in res.data

    user = User.query.filter_by(email='newuser@test.com').first()
    assert user is not None
    assert user.check_password('SecurePassword123!')
    assert not user.check_password('WrongPassword')

    client.post('/auth/logout', follow_redirects=True)
    dup_res = client.post('/auth/signup', data={
        'name': 'Duplicate User',
        'email': user_a.email,
        'password': 'Password123!',
        'confirm_password': 'Password123!',
    }, follow_redirects=True)
    assert b'already registered' in dup_res.data


def test_unauthenticated_access_redirects(client):
    for protected_path in ('/transactions/', '/transactions/add', '/transactions/export', '/reports/', '/auth/profile'):
        res = client.get(protected_path, follow_redirects=False)
        assert res.status_code == 302
        assert '/auth/login' in res.headers['Location']


def test_login_logout_and_profile_management(client, user_a):
    bad_login = client.post('/auth/login', data={
        'email': user_a.email,
        'password': 'WrongPassword123!',
    }, follow_redirects=True)
    assert bad_login.status_code == 200
    assert b'Invalid email or password' in bad_login.data

    login_res = client.post('/auth/login', data={
        'email': user_a.email,
        'password': 'Password123!',
    }, follow_redirects=True)
    assert login_res.status_code == 200

    res_prof = client.post('/auth/profile', data={
        'update_profile': '1',
        'name': 'User A Updated',
    }, follow_redirects=True)
    assert res_prof.status_code == 200
    assert b'Profile settings updated successfully' in res_prof.data
    assert User.query.filter_by(email=user_a.email).first().name == 'User A Updated'

    res_pwd = client.post('/auth/profile', data={
        'change_password': '1',
        'current_password': 'Password123!',
        'new_password': 'NewPassword456!',
        'confirm_new_password': 'NewPassword456!',
    }, follow_redirects=True)
    assert res_pwd.status_code == 200
    assert b'Password changed successfully' in res_pwd.data
    assert User.query.filter_by(email=user_a.email).first().check_password('NewPassword456!')

    assert client.get('/auth/logout').status_code == 405
    logout_res = client.post('/auth/logout', follow_redirects=True)
    assert logout_res.status_code == 200
    assert b'You have been securely logged out' in logout_res.data
