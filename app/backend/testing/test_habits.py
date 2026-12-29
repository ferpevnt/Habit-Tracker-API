from datetime import date, timedelta
from faker import Faker
from database import models

fake = Faker()
today = date.today()
yesterday = today - timedelta(days=1)
tomorrow = today + timedelta(days=1)

def test_create_habit_normal(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    response = auth_client.post(
        "/habits/",
        json={
            "title": word,
            "description": "Test description",
            "emoji": "🎯",
            "color": "#8b5cf6",
            "target_frequency": 7,
        }
    )
    assert response.status_code == 201
    habit = db.query(models.Habit).filter(models.Habit.title == word).first()
    assert habit is not None
    assert habit.user_id == test_user.id
    assert habit.color == "#8b5cf6"

def test_create_habit_duplicate(auth_client, test_user, db):
    word = fake.unique.lexify(text="??????")
    r1 = auth_client.post(
        "/habits/",
        json={"title": word, "color": "#8b5cf6", "target_frequency": 7}
    )
    assert r1.status_code == 201
    response = auth_client.post(
        "/habits/",
        json={"title": word, "color": "#8b5cf6", "target_frequency": 7}
    )
    assert response.status_code == 409

def test_create_habit_with_category(auth_client, test_user, db, test_category):
    word = fake.unique.lexify(text="??????")
    response = auth_client.post(
        "/habits/",
        json={
            "title": word,
            "color": "#8b5cf6",
            "target_frequency": 7,
            "category_id": test_category.id,
        }
    )
    assert response.status_code == 201
    habit = db.query(models.Habit).filter(models.Habit.title == word).first()
    assert habit.category_id == test_category.id

def test_create_habit_with_other_user_category(auth_client, test_user, other_category):
    word = fake.unique.lexify(text="??????")
    response = auth_client.post(
        "/habits/",
        json={
            "title": word,
            "color": "#8b5cf6",
            "target_frequency": 7,
            "category_id": other_category.id,
        }
    )
    assert response.status_code == 409

def test_create_habit_with_nonexistent_category(auth_client):
    response = auth_client.post(
        "/habits/",
        json={
            "title": fake.unique.word(),
            "color": "#8b5cf6",
            "target_frequency": 7,
            "category_id": 999999,
        }
    )
    assert response.status_code == 409

def test_create_habit_unauthorized(client):
    response = client.post(
        "/habits/",
        json={"title": "Test", "color": "#8b5cf6", "target_frequency": 7}
    )
    assert response.status_code == 401

def test_create_habit_missing_title(auth_client):
    response = auth_client.post(
        "/habits/",
        json={"color": "#8b5cf6", "target_frequency": 7}
    )
    assert response.status_code == 422

def test_get_habits_empty(auth_client):
    response = auth_client.get("/habits/")
    assert response.status_code == 200
    assert response.json() == []

def test_get_habits_list(auth_client, test_user, db, test_habit):
    response = auth_client.get("/habits/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["title"] == test_habit.title

def test_get_habits_filter_category(auth_client, test_user, db, test_habit, test_category):
    word = fake.unique.lexify(text="??????")
    auth_client.post(
        "/habits/",
        json={
            "title": word,
            "color": "#8b5cf6",
            "target_frequency": 7,
            "category_id": test_category.id,
        }
    )
    response = auth_client.get(f"/habits/?category_id={test_category.id}")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["category_id"] == test_category.id

def test_get_habits_include_archived(auth_client, test_user, db, test_habit, archived_habit):
    response = auth_client.get("/habits/")
    assert response.status_code == 200
    assert len(response.json()) == 1

    response = auth_client.get("/habits/?include_archived=true")
    assert response.status_code == 200
    assert len(response.json()) == 2

def test_get_habits_sort_title_asc(auth_client, test_user, db):
    db.add(models.Habit(user_id=test_user.id, title="ZZZ", color="#8b5cf6", target_frequency=7))
    db.add(models.Habit(user_id=test_user.id, title="AAA", color="#8b5cf6", target_frequency=7))
    db.commit()
    response = auth_client.get("/habits/?sort=title_asc")
    assert response.status_code == 200
    data = response.json()
    assert data[0]["title"] == "AAA"
    assert data[1]["title"] == "ZZZ"

def test_get_habits_invalid_sort(auth_client):
    response = auth_client.get("/habits/?sort=invalid")
    assert response.status_code == 400

def test_get_habits_current_streak(auth_client, test_user, db, test_habit):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=yesterday))
    db.commit()
    response = auth_client.get("/habits/")
    assert response.status_code == 200
    data = response.json()
    assert data[0]["current_streak"] == 2
    assert data[0]["longest_streak"] == 2

def test_get_habit_normal(auth_client, test_habit):
    response = auth_client.get(f"/habits/{test_habit.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == test_habit.title
    assert data["id"] == test_habit.id

def test_get_habit_not_found(auth_client):
    response = auth_client.get("/habits/999999")
    assert response.status_code == 404

def test_get_habit_other_user(auth_client, other_habit):
    response = auth_client.get(f"/habits/{other_habit.id}")
    assert response.status_code == 404

def test_get_habit_streak(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=yesterday))
    db.commit()
    response = auth_client.get(f"/habits/{test_habit.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["current_streak"] == 2
    assert data["longest_streak"] == 2

def test_get_habit_streak_broken(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today - timedelta(days=5)))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today - timedelta(days=6)))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today - timedelta(days=7)))
    db.commit()
    response = auth_client.get(f"/habits/{test_habit.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["current_streak"] == 0
    assert data["longest_streak"] == 3

def test_get_habit_best_worst_weekdays(auth_client, test_habit, db):
    days_until_monday = (7 - today.weekday()) % 7
    monday = today + timedelta(days=days_until_monday)
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=monday))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=monday - timedelta(days=7)))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=monday - timedelta(days=14)))
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=monday + timedelta(days=1)))
    db.commit()
    response = auth_client.get(f"/habits/{test_habit.id}")
    assert response.status_code == 200
    data = response.json()
    assert any(w.strip() == "Monday" for w in data["best_weekdays"])
    assert any(w.strip() == "Tuesday" for w in data["worst_weekdays"])

def test_update_habit_normal(auth_client, test_habit, db):
    word = fake.unique.lexify(text="??????")
    response = auth_client.put(
        f"/habits/{test_habit.id}",
        json={"title": word, "description": "Updated", "emoji": "🔥"}
    )
    assert response.status_code == 200
    db.commit()
    habit = db.query(models.Habit).filter(models.Habit.id == test_habit.id).first()
    assert habit.title == word
    assert habit.description == "Updated"
    assert habit.emoji == "🔥"

def test_update_habit_duplicate_title(auth_client, test_user, db, test_habit):
    word = fake.unique.lexify(text="??????")
    auth_client.post(
        "/habits/",
        json={"title": word, "color": "#8b5cf6", "target_frequency": 7}
    )
    response = auth_client.put(
        f"/habits/{test_habit.id}",
        json={"title": word}
    )
    assert response.status_code == 409

def test_update_habit_not_found(auth_client):
    response = auth_client.put(
        "/habits/999999",
        json={"title": "NewTitle"}
    )
    assert response.status_code == 404

def test_update_habit_other_user(auth_client, other_habit):
    response = auth_client.put(
        f"/habits/{other_habit.id}",
        json={"title": "NewTitle"}
    )
    assert response.status_code == 404

def test_update_habit_unset_category(auth_client, test_habit, test_category, db):
    test_habit.category_id = test_category.id
    db.commit()
    response = auth_client.put(
        f"/habits/{test_habit.id}",
        json={"category_id": None}
    )
    assert response.status_code == 200
    db.commit()
    habit = db.query(models.Habit).filter(models.Habit.id == test_habit.id).first()
    assert habit.category_id is None

def test_archive_habit_normal(auth_client, test_habit, db):
    response = auth_client.delete(f"/habits/{test_habit.id}")
    assert response.status_code == 204
    db.commit()
    habit = db.query(models.Habit).filter(models.Habit.id == test_habit.id).first()
    assert habit.archived_at is not None

def test_archive_habit_not_found(auth_client):
    response = auth_client.delete("/habits/999999")
    assert response.status_code == 404

def test_archive_habit_other_user(auth_client, other_habit):
    response = auth_client.delete(f"/habits/{other_habit.id}")
    assert response.status_code == 404

def test_restore_habit_normal(auth_client, archived_habit, db):
    response = auth_client.post(f"/habits/{archived_habit.id}/restore")
    assert response.status_code == 200
    db.commit()
    habit = db.query(models.Habit).filter(models.Habit.id == archived_habit.id).first()
    assert habit.archived_at is None

def test_restore_habit_not_archived(auth_client, test_habit):
    response = auth_client.post(f"/habits/{test_habit.id}/restore")
    assert response.status_code == 400

def test_restore_habit_not_found(auth_client):
    response = auth_client.post("/habits/999999/restore")
    assert response.status_code == 404

def test_complete_habit_today(auth_client, test_habit, db):
    response = auth_client.post(f"/habits/{test_habit.id}/complete", json={})
    assert response.status_code == 201
    completion = db.query(models.HabitCompletion).filter(
        models.HabitCompletion.habit_id == test_habit.id
    ).first()
    assert completion is not None
    assert completion.completed_date == today

def test_complete_habit_past_date(auth_client, test_habit, db):
    past = today - timedelta(days=5)
    response = auth_client.post(
        f"/habits/{test_habit.id}/complete",
        json={"done_date": past.isoformat()}
    )
    assert response.status_code == 201
    completion = db.query(models.HabitCompletion).filter(
        models.HabitCompletion.habit_id == test_habit.id
    ).first()
    assert completion.completed_date == past

def test_complete_habit_future_date(auth_client, test_habit):
    response = auth_client.post(
        f"/habits/{test_habit.id}/complete",
        json={"done_date": tomorrow.isoformat()}
    )
    assert response.status_code == 400

def test_complete_habit_duplicate(auth_client, test_habit):
    auth_client.post(f"/habits/{test_habit.id}/complete", json={})
    response = auth_client.post(f"/habits/{test_habit.id}/complete", json={})
    assert response.status_code == 409

def test_complete_habit_with_note(auth_client, test_habit, db):
    response = auth_client.post(
        f"/habits/{test_habit.id}/complete",
        json={"note": "Felt great!"}
    )
    assert response.status_code == 201
    completion = db.query(models.HabitCompletion).filter(
        models.HabitCompletion.habit_id == test_habit.id
    ).first()
    assert completion.note == "Felt great!"

def test_complete_habit_not_found(auth_client):
    response = auth_client.post("/habits/999999/complete", json={})
    assert response.status_code == 404

def test_complete_habit_other_user(auth_client, other_habit):
    response = auth_client.post(f"/habits/{other_habit.id}/complete", json={})
    assert response.status_code == 404

def test_uncomplete_habit_normal(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.commit()
    response = auth_client.delete(
        f"/habits/{test_habit.id}/complete?done_date={today.isoformat()}"
    )
    assert response.status_code == 204
    completion = db.query(models.HabitCompletion).filter(
        models.HabitCompletion.habit_id == test_habit.id
    ).first()
    assert completion is None

def test_uncomplete_habit_not_found(auth_client, test_habit):
    response = auth_client.delete(
        f"/habits/{test_habit.id}/complete?done_date={today.isoformat()}"
    )
    assert response.status_code == 404

def test_uncomplete_habit_future_date(auth_client, test_habit):
    response = auth_client.delete(
        f"/habits/{test_habit.id}/complete?done_date={tomorrow.isoformat()}"
    )
    assert response.status_code == 400

def test_uncomplete_habit_habit_not_found(auth_client):
    response = auth_client.delete(
        f"/habits/999999/complete?done_date={today.isoformat()}"
    )
    assert response.status_code == 404