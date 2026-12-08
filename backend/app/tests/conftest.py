import re
from collections.abc import Iterator

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.config.settings import get_settings
from app.database.mongo import get_database
from app.main import app


@pytest.fixture
def database(monkeypatch):
    mongo_client = mongomock.MongoClient(tz_aware=True)
    test_database = mongo_client.travelwallet_test
    app.dependency_overrides[get_database] = lambda: test_database
    monkeypatch.setattr("app.main.ensure_indexes", lambda: None)
    get_settings().jwt_secret_key = "test-only-signing-key-with-at-least-32-characters"
    yield test_database
    app.dependency_overrides.clear()
    mongo_client.close()


@pytest.fixture
def client(database) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def email_outbox(monkeypatch) -> list[str]:
    messages: list[str] = []

    def capture_email(recipient: str, subject: str, body: str) -> bool:
        messages.append(body)
        return True

    monkeypatch.setattr("app.routes.auth.deliver_email", capture_email)
    return messages


def extract_email_token(message: str) -> str:
    match = re.search(r"token=([A-Za-z0-9_-]+)", message)
    assert match is not None
    return match.group(1)
