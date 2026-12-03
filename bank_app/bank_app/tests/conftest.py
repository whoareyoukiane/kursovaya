import os

# Настройки для тестов должны быть заданы ДО импорта приложения.
os.environ["PBKDF2_ITERATIONS"] = "1000"      # быстрее хеширование в тестах
os.environ["DATABASE_URL"] = "sqlite://"      # основная БД в памяти (в тестах не используется)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture()
def client():
    """Клиент API с чистой in-memory БД для каждого теста."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    test_client.session_factory = factory
    yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
