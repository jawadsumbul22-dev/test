"""Every test receives a disposable in-memory database, never the user's database."""
import os
from unittest.mock import AsyncMock
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "isolated-test-secret-not-for-deployment"
os.environ["SEED_DEMO_DATA"] = "true"
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import get_db
import app.main as main


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
    factory = sessionmaker(engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "SessionLocal", factory)
    monkeypatch.setattr(main, "redis_client", AsyncMock(incr=AsyncMock(return_value=1)))
    def override():
        with factory() as db:
            yield db
    main.app.dependency_overrides[get_db] = override
    yield factory
    main.app.dependency_overrides.clear()
    engine.dispose()
