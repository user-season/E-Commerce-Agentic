def test_register_login_me(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  BOB@example.com ",
            "password": "correct-horse-battery",
            "confirm_password": "correct-horse-battery",
            "full_name": "  Bob Smith  ",
        },
    )
    assert response.status_code == 201, response.text
    user = response.json()
    assert user["email"] == "bob@example.com"
    assert user["full_name"] == "Bob Smith"
    assert user["roles"] == ["CUSTOMER"]
    assert "password_hash" not in user

    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": "BOB@example.com",
            "password": "another-secure-password",
            "full_name": "Bob Smith",
        },
    )
    assert duplicate.status_code == 409

    mismatch = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "password": "correct-horse-battery",
            "confirm_password": "different-password",
            "full_name": "Other Person",
        },
    )
    assert mismatch.status_code == 400

    login = client.post(
        "/api/v1/auth/login",
        json={"email": " BOB@example.com ", "password": "correct-horse-battery"},
    )
    assert login.status_code == 200, login.text
    assert login.json()["token_type"] == "bearer"
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).json()["full_name"] == "Bob Smith"
    assert client.get("/api/v1/auth/me").status_code == 401

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401
    assert bad_login.headers["www-authenticate"] == "Bearer"


def test_auth_validation_rejects_invalid_registration_and_login(client):
    invalid_registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "short",
            "confirm_password": "short",
            "full_name": "  ",
        },
    )
    assert invalid_registration.status_code == 422

    empty_password = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": ""},
    )
    assert empty_password.status_code == 422
