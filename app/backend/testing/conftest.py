import sys
import os
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
app_dir = os.path.abspath(os.path.join(backend_dir, ".."))
sys.path.insert(0, app_dir)
sys.path.insert(0, backend_dir)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.database import Base, get_db
from main import app
from database import models
from testcontainers.community.postgres import PostgresContainer
import fakeredis
from security.security import get_current_user, hash_password
from datetime import date, datetime, timedelta

@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:15") as postgres:
        yield postgres

@pytest.fixture(scope="session")
def engine(postgres_container):
    url = postgres_container.get_connection_url()
    url = url.replace("postgresql+psycopg2://", "postgresql+psycopg://")
    url = url.replace("postgresql://", "postgresql+psycopg://")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()

@pytest.fixture
def db(engine):
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())

@pytest.fixture
def client(db):
    def override_get_db():
        yield db
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

@pytest.fixture
def test_user(db):
    user = models.User(
        name="Test User",
        email="test@example.com",
        hashed_password=hash_password("password"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@pytest.fixture
def auth_client(client, test_user):
    app.dependency_overrides[get_current_user] = lambda: test_user
    yield client
    app.dependency_overrides.pop(get_current_user, None)

@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("security.redis_client.redis_client", fake)
    monkeypatch.setattr("routers.auth.redis_client", fake)
    monkeypatch.setattr("routers.profile.redis_client", fake)
    monkeypatch.setattr("routers.statistics.redis_client", fake)

    yield fake
    fake.flushall()

@pytest.fixture(autouse=True)
def disable_limiter(monkeypatch):
    monkeypatch.setattr("security.limiter.limiter.enabled", False)
    yield

@pytest.fixture
def other_user(db):
    user = models.User(
        name="Other User",
        email="other@example.com",
        hashed_password=hash_password("password"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def other_category(db, other_user):
    category = models.Category(
        user_id=other_user.id,
        name="Other Category",
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category

@pytest.fixture
def test_category(db, test_user):
    category = models.Category(
        user_id=test_user.id,
        name="Test Category",
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category

@pytest.fixture
def other_category(db, other_user):
    category = models.Category(
        user_id=other_user.id,
        name="Other Category",
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@pytest.fixture
def test_habit(db, test_user):
    habit = models.Habit(
        user_id=test_user.id,
        title="Test Habit",
        description="Test description",
        emoji="🎯",
        color="#8b5cf6",
        target_frequency=7,
        reminder_time="09:00",
    )
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit

@pytest.fixture
def archived_habit(db, test_user):
    habit = models.Habit(
        user_id=test_user.id,
        title="Archived Habit",
        color="#8b5cf6",
        target_frequency=7,
        archived_at=datetime.now(),
    )
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit

@pytest.fixture
def other_habit(db, other_user):
    habit = models.Habit(
        user_id=other_user.id,
        title="Other Habit",
        color="#8b5cf6",
        target_frequency=7,
    )
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit

@pytest.fixture
def mock_email(monkeypatch):
    sent_codes = {}

    async def fake_send(email: str, code: str):
        sent_codes[email] = code

    monkeypatch.setattr("routers.auth.send_verification_code", fake_send, raising=False)
    monkeypatch.setattr("routers.auth.send_reset_password_code", fake_send, raising=False)
    monkeypatch.setattr("routers.auth.send_update_email_code", fake_send, raising=False)
    monkeypatch.setattr("routers.profile.send_verification_code", fake_send, raising=False)
    monkeypatch.setattr("routers.profile.send_reset_password_code", fake_send, raising=False)
    monkeypatch.setattr("routers.profile.send_update_email_code", fake_send, raising=False)
    yield sent_codes