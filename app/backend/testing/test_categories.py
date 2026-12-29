from faker import Faker
from database import models

fake = Faker()

def test_create_category_normal(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????").capitalize()
    response = auth_client.post(
        "/categories/",
        json={
            "name": word,
            "emoji": "😊",
            "color": "#800080"
            })
    assert response.status_code == 201
    category = db.query(
        models.Category
    ).filter(
        models.Category.name == word,
    ).first()
    assert category is not None
    assert category.user_id == test_user.id

def test_create_category_short_name(auth_client, test_user):
    word = "aa"
    response = auth_client.post("/categories/", json={"name": word})
    assert response.status_code == 422

def test_create_category_invalid_color(auth_client, test_user):
    word = fake.unique.lexify(text="??????").capitalize()
    response = auth_client.post(
        "/categories/",
        json={
            "name": word,
            "color": "12345"
        })
    assert response.status_code == 422

def test_create_category_unauthorized(client):
    response = client.post("/categories/", json={"name": "Football"})
    assert response.status_code == 401

def test_create_category_duplicate(auth_client):
    auth_client.post("/categories/", json={"name": "Health"})
    response = auth_client.post("/categories/", json={"name": "Health"})
    assert response.status_code == 409

def test_create_category_missing_value(auth_client):
    response = auth_client.post("/categories/", json={"color": "#800080"})
    assert response.status_code == 422

def test_get_categories_empty(auth_client):
    response = auth_client.get("/categories/")
    assert response.status_code == 200
    assert response.json() == []

def test_get_categories_list(auth_client, test_user, db):
    word1 = fake.unique.lexify(text="??????")
    word2 = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word1})
    auth_client.post("/categories/", json={"name": word2})
    response = auth_client.get("/categories/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    names = {c["name"] for c in data}
    assert names == {word1.capitalize(), word2.capitalize()}

def test_get_category_normal(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category
        ).filter(
        models.Category.name == word.capitalize()
        ).first()
    response = auth_client.get(f"/categories/{category.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == word.capitalize()
    assert data["id"] == category.id

def test_get_category_not_found(auth_client):
    response = auth_client.get("/categories/999999")
    assert response.status_code == 404

def test_get_category_other_user(auth_client, other_category):
    response = auth_client.get(f"/categories/{other_category.id}")
    assert response.status_code == 404

def test_get_category_habits_empty(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category
        ).filter(
        models.Category.name == word.capitalize()
        ).first()
    response = auth_client.get(f"/categories/{category.id}/habits")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == category.id
    assert data["habits"] == []

def test_get_category_habits_with_habits(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category).filter(
        models.Category.name == word.capitalize()
        ).first()
    habit = models.Habit(
        user_id=test_user.id,
        category_id=category.id,
        title="Test Habit",
        target_frequency=7,
        color="#8b5cf6",
    )
    db.add(habit)
    db.commit()
    response = auth_client.get(f"/categories/{category.id}/habits")
    assert response.status_code == 200
    data = response.json()
    assert len(data["habits"]) == 1
    assert data["habits"][0]["title"] == "Test Habit"

def test_update_category_normal(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category
        ).filter(
        models.Category.name == word.capitalize()
        ).first()
    new_word = fake.unique.word().lower()
    response = auth_client.put(
        f"/categories/{category.id}",
        json={"name": new_word, "emoji": "😊", "color": "#800080"}
    )
    assert response.status_code == 200
    db.commit()
    category = db.query(
        models.Category
        ).filter(
        models.Category.id == category.id
        ).first()
    assert category.name == new_word.capitalize()
    assert category.emoji == "😊"
    assert category.color == "#800080"

def test_update_category_not_found(auth_client):
    response = auth_client.put(
        "/categories/999999",
        json={"name": "NewName"}
    )
    assert response.status_code == 404

def test_update_category_other_user(auth_client, other_category):
    response = auth_client.put(
        f"/categories/{other_category.id}",
        json={"name": "NewName"}
    )
    assert response.status_code == 404

def test_update_category_duplicate(auth_client, test_user, db):
    word1 = fake.unique.lexify(text="??????")
    word2 = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word1})
    auth_client.post("/categories/", json={"name": word2})
    category = db.query(models.Category).filter(
        models.Category.name == word1.capitalize()
    ).first()
    response = auth_client.put(
        f"/categories/{category.id}",
        json={"name": word2}
    )
    assert response.status_code == 409

def test_update_category_invalid_color(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category
        ).filter(
        models.Category.name == word.capitalize()
        ).first()
    response = auth_client.put(
        f"/categories/{category.id}",
        json={"color": "invalid"}
    )
    assert response.status_code == 422

def test_delete_category_normal(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    auth_client.post("/categories/", json={"name": word})
    category = db.query(
        models.Category
        ).filter(
        models.Category.name == word.capitalize()
        ).first()
    response = auth_client.delete(f"/categories/{category.id}")
    assert response.status_code == 204
    category = db.query(models.Category).filter(
        models.Category.id == category.id
    ).first()
    assert category is None

def test_delete_category_not_found(auth_client):
    response = auth_client.delete("/categories/999999")
    assert response.status_code == 404

def test_delete_category_other_user(auth_client, other_category):
    response = auth_client.delete(f"/categories/{other_category.id}")
    assert response.status_code == 404