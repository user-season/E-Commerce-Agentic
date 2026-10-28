def test_register_login_me(client):
    r = client.post('/api/v1/auth/register', json={
        'email': 'BOB@example.com', 'password': 'correct-horse-battery', 'full_name': 'Bob Smith'
    })
    assert r.status_code == 201, r.text
    assert r.json()['email'] == 'bob@example.com'
    assert 'password_hash' not in r.json()
    assert client.post('/api/v1/auth/register', json={
        'email': 'bob@example.com', 'password': 'another-secure-password', 'full_name': 'Bob Smith'
    }).status_code == 409
    response = client.post('/api/v1/auth/login', json={
        'email': 'bob@example.com', 'password': 'correct-horse-battery'
    })
    assert response.status_code == 200, response.text
    headers = {'Authorization': f"Bearer {response.json()['access_token']}"}
    assert client.get('/api/v1/auth/me', headers=headers).json()['full_name'] == 'Bob Smith'
    assert client.get('/api/v1/auth/me').status_code == 401
    assert client.post('/api/v1/auth/login', json={
        'email': 'bob@example.com', 'password': 'wrong'
    }).status_code == 401
