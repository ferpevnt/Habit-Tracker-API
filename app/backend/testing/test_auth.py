from database import models

NEW_EMAIL = "newuser@example.com"
NEW_PASSWORD = "SecurePass123!"
NEW_NAME = "New User"

def test_send_code_normal(client, mock_email):
    response = client.post("/auth/email", params={"email": NEW_EMAIL})
    assert response.status_code == 200
    assert NEW_EMAIL in mock_email

def test_send_code_already_registered(client, mock_email, test_user):
    response = client.post("/auth/email", params={"email": test_user.email})
    assert response.status_code == 409

def test_send_code_invalid_email(client, mock_email):
    response = client.post("/auth/email", params={"email": "not-an-email"})
    assert response.status_code == 422

def test_confirm_code_normal(client, mock_email):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    response = client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": code
    })
    assert response.status_code == 200
    assert "check_token" in response.cookies

def test_confirm_code_wrong(client, mock_email):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    response = client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": "000000"
    })
    assert response.status_code == 400

def test_confirm_code_missing(client, mock_email):
    response = client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": "123456"
    })
    assert response.status_code == 400

def test_signup_normal(client, mock_email, db):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": code
    })
    response = client.post("/auth/signup", json={
        "name": NEW_NAME,
        "password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD
    })
    assert response.status_code == 201
    user = db.query(models.User).filter(models.User.email == NEW_EMAIL).first()
    assert user is not None
    assert user.name == NEW_NAME

def test_signup_no_cookie(client):
    response = client.post("/auth/signup", json={
        "name": NEW_NAME,
        "password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_signup_invalid_token(client):
    client.cookies.set("check_token", "invalid_token_xyz")
    response = client.post("/auth/signup", json={
        "name": NEW_NAME,
        "password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_signup_missing_name(client, mock_email):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": code
    })
    response = client.post("/auth/signup", json={
        "password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD
    })
    assert response.status_code == 422

def test_signup_password_mismatch(client, mock_email):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": code
    })
    response = client.post("/auth/signup", json={
        "name": NEW_NAME,
        "password": NEW_PASSWORD,
        "confirm_password": "DifferentPass123!"
    })
    assert response.status_code == 422

def test_full_signup_then_login(client, mock_email, db):
    client.post("/auth/email", params={"email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    client.post("/auth/email/confirm", params={
        "email": NEW_EMAIL,
        "code": code
    })
    r1 = client.post("/auth/signup", json={
        "name": NEW_NAME,
        "password": NEW_PASSWORD,
        "confirm_password": NEW_PASSWORD
    })
    assert r1.status_code == 201

    r2 = client.post("/auth/login", json={
        "email": NEW_EMAIL,
        "password": NEW_PASSWORD
    })
    assert r2.status_code == 200
    assert "access_token" in r2.cookies
    assert "refresh_token" in r2.cookies

def test_login_normal(client, test_user):
    response = client.post("/auth/login", json={
        "email": test_user.email,
        "password": "password"
    })
    assert response.status_code == 200
    assert "access_token" in response.cookies
    assert "refresh_token" in response.cookies

def test_login_wrong_password(client, test_user):
    response = client.post("/auth/login", json={
        "email": test_user.email,
        "password": "wrongpassword"
    })
    assert response.status_code == 401

def test_login_nonexistent_email(client):
    response = client.post("/auth/login", json={
        "email": "nonexistent@example.com",
        "password": "wrongpassword"
    })
    assert response.status_code == 401

def test_login_email_case_insensitive(client, test_user):
    response = client.post("/auth/login", json={
        "email": test_user.email.upper(),
        "password": "password"
    })
    assert response.status_code == 200

def test_login_missing_password(client, test_user):
    response = client.post("/auth/login", json={
        "email": test_user.email
    })
    assert response.status_code == 422

def test_refresh_normal(client, test_user):
    client.post("/auth/login", json={
        "email": test_user.email,
        "password": "password"
    })
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert "access_token" in response.cookies
    assert "refresh_token" in response.cookies

def test_refresh_no_token(client):
    response = client.post("/auth/refresh")
    assert response.status_code == 401

def test_refresh_after_logout(client, test_user):
    client.post("/auth/login", json={
        "email": test_user.email,
        "password": "password"
    })
    client.post("/auth/logout")
    response = client.post("/auth/refresh")
    assert response.status_code == 401

def test_logout_normal(client, test_user):
    client.post("/auth/login", json={
        "email": test_user.email,
        "password": "password"
    })
    response = client.post("/auth/logout")
    assert response.status_code == 200

def test_logout_no_token(client):
    response = client.post("/auth/logout")
    assert response.status_code == 200