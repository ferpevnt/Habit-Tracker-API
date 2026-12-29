from datetime import date, datetime, timedelta
from database import models

today = date.today()

def test_overview_empty(auth_client):
    response = auth_client.get("/stats/overview?period=week")
    assert response.status_code == 200
    data = response.json()
    assert data["period"] == "week"
    assert data["total_habits"] == 0
    assert data["active_habits"] == 0
    assert data["archived_habits"] == 0
    assert data["total_completions"] == 0
    assert data["completion_rate"] == 0.0
    assert data["total_categories"] == 0
    assert data["best_habit"] is None
    assert data["worst_habit"] is None

def test_overview_with_habits(auth_client, test_user, db):
    db.add(models.Habit(user_id=test_user.id, title="Habit1", color="#8b5cf6", target_frequency=7))
    db.add(models.Habit(user_id=test_user.id, title="Habit2", color="#8b5cf6", target_frequency=7))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    assert response.status_code == 200
    data = response.json()
    assert data["total_habits"] == 2
    assert data["active_habits"] == 2
    assert data["archived_habits"] == 0

def test_overview_with_archived_habit(auth_client, test_user, db):
    db.add(models.Habit(user_id=test_user.id, title="Active", color="#8b5cf6", target_frequency=7))
    db.add(models.Habit(
        user_id=test_user.id, title="Archived", color="#8b5cf6",
        target_frequency=7, archived_at=datetime.now()
    ))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    data = response.json()
    assert data["total_habits"] == 2
    assert data["active_habits"] == 1
    assert data["archived_habits"] == 1

def test_overview_with_completions(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    data = response.json()
    assert data["total_completions"] == 1
    assert data["completion_rate"] > 0

def test_overview_archived_not_counted_in_rate(auth_client, test_user, db):
    h1 = models.Habit(user_id=test_user.id, title="Active", color="#8b5cf6", target_frequency=7)
    h2 = models.Habit(
        user_id=test_user.id, title="Archived", color="#8b5cf6",
        target_frequency=7, archived_at=datetime.now()
    )
    db.add_all([h1, h2])
    db.commit()
    db.refresh(h1)
    db.refresh(h2)
    db.add(models.HabitCompletion(habit_id=h1.id, completed_date=today))
    db.add(models.HabitCompletion(habit_id=h2.id, completed_date=today))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    data = response.json()
    assert data["total_completions"] == 1  

def test_overview_best_worst_habit(auth_client, test_user, db):
    h1 = models.Habit(user_id=test_user.id, title="Best", color="#8b5cf6", target_frequency=7)
    h2 = models.Habit(user_id=test_user.id, title="Worst", color="#8b5cf6", target_frequency=7)
    db.add_all([h1, h2])
    db.commit()
    db.refresh(h1)
    db.refresh(h2)
    db.add(models.HabitCompletion(habit_id=h1.id, completed_date=today))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    data = response.json()
    assert data["best_habit"]["id"] == h1.id
    assert data["worst_habit"]["id"] == h2.id

def test_overview_single_habit_no_worst(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    data = response.json()
    assert data["best_habit"]["id"] == test_habit.id
    assert data["worst_habit"] is None

def test_overview_period_filtering(auth_client, test_habit, db):
    old = today - timedelta(days=400)
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=old))
    db.commit()
    for period in ["week", "month", "year"]:
        response = auth_client.get(f"/stats/overview?period={period}")
        assert response.json()["total_completions"] == 0

def test_overview_invalid_period(auth_client):
    response = auth_client.get("/stats/overview?period=invalid")
    assert response.status_code == 400

def test_overview_unauthorized(client):
    response = client.get("/stats/overview?period=week")
    assert response.status_code == 401

def test_overview_excludes_other_users(auth_client, db):
    from security.security import hash_password
    other = models.User(
        name="Other", email="other@example.com",
        hashed_password=hash_password("password")
    )
    db.add(other)
    db.commit()
    db.refresh(other)
    db.add(models.Habit(user_id=other.id, title="Other's", color="#8b5cf6", target_frequency=7))
    db.commit()
    response = auth_client.get("/stats/overview?period=week")
    assert response.json()["total_habits"] == 0

def test_weekdays_empty(auth_client):
    response = auth_client.get("/stats/weekdays?period=week")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 7
    assert all(d["completions"] == 0 for d in data)

def test_weekdays_with_completion(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.commit()
    response = auth_client.get("/stats/weekdays?period=week")
    data = response.json()
    today_iso = today.isoweekday()  # 1-7
    today_entry = next(d for d in data if d["weekday_num"] == today_iso)
    assert today_entry["completions"] == 1
    assert sum(d["completions"] for d in data) == 1

def test_weekdays_period_filtering(auth_client, test_habit, db):
    old = today - timedelta(days=400)
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=old))
    db.commit()
    for period in ["week", "month", "year"]:
        response = auth_client.get(f"/stats/weekdays?period={period}")
        data = response.json()
        assert sum(d["completions"] for d in data) == 0

def test_weekdays_invalid_period(auth_client):
    response = auth_client.get("/stats/weekdays?period=invalid")
    assert response.status_code == 400

def test_heatmap_empty(auth_client):
    response = auth_client.get(f"/stats/heatmap?year={today.year}")
    assert response.status_code == 200
    data = response.json()
    assert data["year"] == today.year
    assert all(d["count"] == 0 for d in data["days"])
    assert all(d["level"] == 0 for d in data["days"])

def test_heatmap_with_completion(auth_client, test_habit, db):
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=today))
    db.commit()
    response = auth_client.get(f"/stats/heatmap?year={today.year}")
    data = response.json()
    today_entry = next(d for d in data["days"] if d["date"] == today.isoformat())
    assert today_entry["count"] == 1
    assert today_entry["level"] == 1

def test_heatmap_habit_filter(auth_client, test_user, db):
    h1 = models.Habit(user_id=test_user.id, title="H1", color="#8b5cf6", target_frequency=7)
    h2 = models.Habit(user_id=test_user.id, title="H2", color="#8b5cf6", target_frequency=7)
    db.add_all([h1, h2])
    db.commit()
    db.refresh(h1)
    db.refresh(h2)
    db.add(models.HabitCompletion(habit_id=h1.id, completed_date=today))
    db.add(models.HabitCompletion(habit_id=h2.id, completed_date=today))
    db.commit()

    response = auth_client.get(f"/stats/heatmap?year={today.year}")
    days_all = {d["date"]: d["count"] for d in response.json()["days"]}
    assert days_all[today.isoformat()] == 2

    response = auth_client.get(f"/stats/heatmap?year={today.year}&habit_id={h1.id}")
    days_h1 = {d["date"]: d["count"] for d in response.json()["days"]}
    assert days_h1[today.isoformat()] == 1

def test_heatmap_invalid_year(auth_client):
    response = auth_client.get("/stats/heatmap?year=1999")
    assert response.status_code == 400

def test_heatmap_past_year(auth_client, test_habit, db):
    past = date(today.year - 1, 6, 15)
    db.add(models.HabitCompletion(habit_id=test_habit.id, completed_date=past))
    db.commit()
    response = auth_client.get(f"/stats/heatmap?year={today.year - 1}")
    days = {d["date"]: d["count"] for d in response.json()["days"]}
    assert days[past.isoformat()] == 1

def test_by_category_empty(auth_client):
    response = auth_client.get("/stats/by-category?period=week")
    assert response.status_code == 200
    data = response.json()
    assert data["categories"] == []
    assert data["uncategorized"]["habits_count"] == 0
    assert data["uncategorized"]["completions"] == 0
    assert data["uncategorized"]["completion_rate"] == 0.0

def test_by_category_with_data(auth_client, test_user, db):
    cat = models.Category(user_id=test_user.id, name="Health")
    db.add(cat)
    db.commit()
    db.refresh(cat)

    h1 = models.Habit(
        user_id=test_user.id, title="H1", color="#8b5cf6",
        target_frequency=7, category_id=cat.id
    )
    h2 = models.Habit(user_id=test_user.id, title="H2", color="#8b5cf6", target_frequency=7)
    db.add_all([h1, h2])
    db.commit()
    db.refresh(h1)
    db.refresh(h2)
    db.add(models.HabitCompletion(habit_id=h1.id, completed_date=today))
    db.add(models.HabitCompletion(habit_id=h2.id, completed_date=today))
    db.commit()

    response = auth_client.get("/stats/by-category?period=week")
    data = response.json()

    health = next((c for c in data["categories"] if c["name"] == "Health"), None)
    assert health is not None
    assert health["habits_count"] == 1
    assert health["completions"] == 1
    assert health["completion_rate"] > 0

    assert data["uncategorized"]["habits_count"] == 1
    assert data["uncategorized"]["completions"] == 1

def test_by_category_period_filtering(auth_client, test_user, db):
    cat = models.Category(user_id=test_user.id, name="Health")
    db.add(cat)
    db.commit()
    db.refresh(cat)
    h1 = models.Habit(
        user_id=test_user.id, title="H1", color="#8b5cf6",
        target_frequency=7, category_id=cat.id
    )
    db.add(h1)
    db.commit()
    db.refresh(h1)
    old = today - timedelta(days=400)
    db.add(models.HabitCompletion(habit_id=h1.id, completed_date=old))
    db.commit()
    for period in ["week", "month", "year"]:
        response = auth_client.get(f"/stats/by-category?period={period}")
        data = response.json()
        health = next(c for c in data["categories"] if c["name"] == "Health")
        assert health["completions"] == 0

def test_by_category_invalid_period(auth_client):
    response = auth_client.get("/stats/by-category?period=invalid")
    assert response.status_code == 400

def test_by_category_unauthorized(client):
    response = client.get("/stats/by-category?period=week")
    assert response.status_code == 401