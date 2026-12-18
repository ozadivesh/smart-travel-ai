from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app.database.database import Base, get_db
from app.models.models import Attraction, Destination


@pytest.fixture()
def client(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    main_module.get_db = override_get_db
    main_module.app.dependency_overrides[get_db] = override_get_db

    with TestClient(main_module.app) as test_client:
        yield test_client, testing_session

    main_module.app.dependency_overrides.clear()


def test_health(client):
    test_client, _ = client
    response = test_client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_registration_login_me_and_validation(client):
    test_client, _ = client

    registered = test_client.post("/api/auth/register", json={
        "name": "Core User",
        "email": "CORE@example.com",
        "password": "secure123",
    })
    assert registered.status_code == 201
    token = registered.json()["access_token"]

    me = test_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "core@example.com"

    logged_in = test_client.post("/api/auth/login", json={
        "email": "CORE@example.com",
        "password": "secure123",
    })
    assert logged_in.status_code == 200

    invalid_login = test_client.post("/api/auth/login", json={
        "email": "core@example.com",
        "password": "wrong-password",
    })
    assert invalid_login.status_code == 401


def test_duplicate_registration_and_request_validation_format(client):
    test_client, _ = client
    payload = {"name": "Core User", "email": "core2@example.com", "password": "secure123"}
    assert test_client.post("/api/auth/register", json=payload).status_code == 201

    duplicate = test_client.post("/api/auth/register", json=payload)
    assert duplicate.status_code == 409

    invalid = test_client.post("/api/auth/register", json={
        "name": "A",
        "email": "not-an-email",
        "password": "x",
    })
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == 422


def test_database_seeding_is_idempotent(client):
    test_client, testing_session = client

    with testing_session() as db:
        destination_count = db.query(Destination).count()
        attraction_count = db.query(Attraction).count()

    assert destination_count == 5
    assert attraction_count == 15

    for _ in range(2):
        test_client.get("/api/destinations")

    with testing_session() as db:
        assert db.query(Destination).count() == 5
        assert db.query(Attraction).count() == 15
