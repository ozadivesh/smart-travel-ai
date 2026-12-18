from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app.database.database import Base, get_db


@pytest.fixture()
def client(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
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
        yield test_client

    main_module.app.dependency_overrides.clear()


def register(client: TestClient):
    response = client.post("/api/auth/register", json={
        "name": "Test Traveler",
        "email": "traveler@example.com",
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_destination_list_is_seeded(client: TestClient):
    response = client.get("/api/destinations")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5
    assert data[0]["name"]
    assert data[0]["attractions"]


def test_destination_detail_and_search(client: TestClient):
    detail = client.get("/api/destinations/1")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Araku Valley"

    search = client.get("/api/destinations", params={"search": "Hampi"})
    assert search.status_code == 200
    assert [item["name"] for item in search.json()] == ["Hampi"]

    missing = client.get("/api/destinations/999")
    assert missing.status_code == 404


def test_destination_category_and_pagination_validation(client: TestClient):
    category = client.get("/api/destinations", params={"category": "Beaches"})
    assert category.status_code == 200
    assert any(item["name"] == "Goa" for item in category.json())

    invalid_limit = client.get("/api/destinations", params={"limit": 101})
    assert invalid_limit.status_code == 422


def test_authenticated_destination_crud(client: TestClient):
    headers = register(client)

    created = client.post("/api/destinations", headers=headers, json={
        "name": "Coorg",
        "country": "India",
        "region": "Karnataka",
        "description": "Coffee hills and misty forests.",
        "interests": "Nature Mountains Coffee",
        "estimated_cost": 18000,
        "latitude": 12.3375,
        "longitude": 75.8069,
        "rating": 4.6,
    })
    assert created.status_code == 201
    destination_id = created.json()["id"]

    updated = client.put(
        f"/api/destinations/{destination_id}",
        headers=headers,
        json={"description": "Updated description", "estimated_cost": 19000},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated description"

    deleted = client.delete(f"/api/destinations/{destination_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_destination_mutation_requires_authentication_and_validates_duplicate(client: TestClient):
    anonymous = client.post("/api/destinations", json={"name": "New Place"})
    assert anonymous.status_code == 401

    headers = register(client)
    duplicate = client.post(
        "/api/destinations",
        headers=headers,
        json={"name": "Araku Valley"},
    )
    assert duplicate.status_code == 409

    invalid = client.post(
        "/api/destinations",
        headers=headers,
        json={"name": "X", "latitude": 100},
    )
    assert invalid.status_code == 422
