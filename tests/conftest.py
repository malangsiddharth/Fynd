import pytest
from fastapi.testclient import TestClient

from app.main import app, seed_default


@pytest.fixture()
def client():
    """Known-state fixture: reseed the store before each test."""
    seed_default()
    with TestClient(app) as c:
        yield c