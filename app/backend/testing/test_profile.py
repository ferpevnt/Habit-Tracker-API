from database import models
from security.security import verify_password

NEW_EMAIL = "newemail@example.com"
NEW_PASSWORD = "NewSecurePass123!"

def test_get_me_normal(auth_client, test_user):
    response = auth_client.get("/profile/me")
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_user.email
    assert data["name"] == test_user.name

def test_get_me_unauthorized(client):
    response = client.get("/profile/me")
    assert response.status_code == 401

def test_update_me_name(auth_client, test_user, db):
    response = auth_client.put("/profile/me", json={"name": "New Name"})
    assert response.status_code == 200
    db.commit()
    user = db.query(models.User).filter(models.User.id == test_user.id).first()
    assert user.name == "New Name"

def test_update_me_timezone(auth_client, test_user, db):
    response = auth_client.put("/profile/me", json={"timezone": "Europe/Kyiv"})
    assert response.status_code == 200
    db.commit()
    user = db.query(models.User).filter(models.User.id == test_user.id).first()
    assert user.timezone == "Europe/Kyiv"

def test_update_me_invalid_timezone(auth_client):
    response = auth_client.put("/profile/me", json={"timezone": "Invalid/Zone"})
    assert response.status_code == 422

def test_update_me_no_fields(auth_client):
    response = auth_client.put("/profile/me", json={})
    assert response.status_code == 400

def test_update_me_unauthorized(client):
    response = client.put("/profile/me", json={"name": "New Name"})
    assert response.status_code == 401

def test_change_password_normal(auth_client, test_user, db):
    response = auth_client.put("/profile/password", json={
        "current_password": "password",
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 200
    db.commit()
    user = db.query(models.User).filter(models.User.id == test_user.id).first()
    assert verify_password(NEW_PASSWORD, user.hashed_password)

def test_change_password_wrong_current(auth_client):
    response = auth_client.put("/profile/password", json={
        "current_password": "wrongpassword",
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_change_password_same(auth_client):
    response = auth_client.put("/profile/password", json={
        "current_password": "password",
        "new_password": "password"
    })
    assert response.status_code == 422

def test_change_password_weak(auth_client):
    response = auth_client.put("/profile/password", json={
        "current_password": "password",
        "new_password": "weak"
    })
    assert response.status_code == 422

def test_change_password_unauthorized(client):
    response = client.put("/profile/password", json={
        "current_password": "password",
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 401

def test_forgot_password_normal(client, mock_email, test_user):
    response = client.post("/profile/forgot_password", params={
        "email": test_user.email
    })
    assert response.status_code == 200
    assert test_user.email in mock_email

def test_forgot_password_nonexistent(client, mock_email):
    response = client.post("/profile/forgot_password", params={
        "email": "nonexistent@example.com"
    })
    assert response.status_code == 200

def test_forgot_password_invalid_email(client):
    response = client.post("/profile/forgot_password", params={
        "email": "not-an-email"
    })
    assert response.status_code == 422

def test_reset_password_normal(client, mock_email, test_user, db):
    client.post("/profile/forgot_password", params={"email": test_user.email})
    code = mock_email[test_user.email]
    response = client.post("/profile/reset_password", json={
        "email": test_user.email,
        "code": code,
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 200
    db.commit()
    user = db.query(models.User).filter(models.User.id == test_user.id).first()
    assert verify_password(NEW_PASSWORD, user.hashed_password)

def test_reset_password_wrong_code(client, mock_email, test_user):
    client.post("/profile/forgot_password", params={"email": test_user.email})
    response = client.post("/profile/reset_password", json={
        "email": test_user.email,
        "code": "000000",
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_reset_password_no_code(client, test_user):
    response = client.post("/profile/reset_password", json={
        "email": test_user.email,
        "code": "123456",
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_reset_password_weak_password(client, mock_email, test_user):
    client.post("/profile/forgot_password", params={"email": test_user.email})
    code = mock_email[test_user.email]
    response = client.post("/profile/reset_password", json={
        "email": test_user.email,
        "code": code,
        "new_password": "weak"
    })
    assert response.status_code == 422

def test_reset_password_nonexistent_user(client, mock_email):
    client.post("/profile/forgot_password", params={"email": "nonexistent@example.com"})
    code = mock_email["nonexistent@example.com"]
    response = client.post("/profile/reset_password", json={
        "email": "nonexistent@example.com",
        "code": code,
        "new_password": NEW_PASSWORD
    })
    assert response.status_code == 400

def test_send_email_code_normal(auth_client, mock_email, test_user):
    response = auth_client.post("/profile/email", params={
        "new_email": NEW_EMAIL
    })
    assert response.status_code == 200
    assert NEW_EMAIL in mock_email

def test_send_email_code_same_email(auth_client, test_user):
    response = auth_client.post("/profile/email", params={
        "new_email": test_user.email
    })
    assert response.status_code == 400

def test_send_email_code_unauthorized(client):
    response = client.post("/profile/email", params={
        "new_email": NEW_EMAIL
    })
    assert response.status_code == 401

def test_update_email_normal(auth_client, mock_email, test_user, db):
    auth_client.post("/profile/email", params={"new_email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    response = auth_client.put("/profile/email", json={
        "new_email": NEW_EMAIL,
        "code": code,
        "current_password": "password"
    })
    assert response.status_code == 200
    db.commit()
    user = db.query(models.User).filter(models.User.id == test_user.id).first()
    assert user.email == NEW_EMAIL

def test_update_email_wrong_code(auth_client, mock_email):
    auth_client.post("/profile/email", params={"new_email": NEW_EMAIL})
    response = auth_client.put("/profile/email", json={
        "new_email": NEW_EMAIL,
        "code": "000000",
        "current_password": "password"
    })
    assert response.status_code == 400

def test_update_email_no_code(auth_client):
    response = auth_client.put("/profile/email", json={
        "new_email": NEW_EMAIL,
        "code": "123456",
        "current_password": "password"
    })
    assert response.status_code == 400

def test_update_email_wrong_password(auth_client, mock_email):
    auth_client.post("/profile/email", params={"new_email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    response = auth_client.put("/profile/email", json={
        "new_email": NEW_EMAIL,
        "code": code,
        "current_password": "wrongpassword"
    })
    assert response.status_code == 400

def test_update_email_already_registered(auth_client, mock_email, other_user):
    auth_client.post("/profile/email", params={"new_email": NEW_EMAIL})
    code = mock_email[NEW_EMAIL]
    response = auth_client.put("/profile/email", json={
        "new_email": other_user.email,
        "code": code,
        "current_password": "password"
    })
    assert response.status_code == 400

def test_update_email_unauthorized(client):
    response = client.put("/profile/email", json={
        "new_email": NEW_EMAIL,
        "code": "123456",
        "current_password": "password"
    })
    assert response.status_code == 401