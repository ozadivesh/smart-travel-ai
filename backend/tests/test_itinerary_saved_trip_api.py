from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app.database.database import Base, get_db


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
        yield test_client

    main_module.app.dependency_overrides.clear()


def auth_headers(client: TestClient, email="itinerary@example.com"):
    response = client.post("/api/auth/register", json={
        "name": "Itinerary User",
        "email": email,
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_itinerary_generate_list_get_update_delete(client: TestClient):
    headers = auth_headers(client)

    generated = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-22",
        "budget": 21000,
        "travelers": 2,
        "interests": ["Historical places", "Nature"],
        "transportation": "Train",
    })
    assert generated.status_code == 200
    itinerary = generated.json()
    itinerary_id = itinerary["id"]
    assert itinerary["duration"] == 3
    assert len(itinerary["days"]) == 3

    listed = client.get("/api/itineraries", headers=headers)
    assert listed.status_code == 200
    assert any(item["id"] == itinerary_id for item in listed.json())

    detail = client.get(f"/api/itinerary/{itinerary_id}", headers=headers)
    assert detail.status_code == 200

    updated = client.put(
        f"/api/itinerary/{itinerary_id}",
        headers=headers,
        json={"title": "Hampi Heritage Escape", "budget": 24000},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Hampi Heritage Escape"

    deleted = client.delete(f"/api/itinerary/{itinerary_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_itinerary_validation_and_ownership(client: TestClient):
    headers = auth_headers(client)

    invalid_dates = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": "2026-12-22",
        "return_date": "2026-12-20",
        "budget": 20000,
        "travelers": 2,
    })
    assert invalid_dates.status_code == 422

    generated = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Goa",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-21",
        "budget": 25000,
        "travelers": 2,
    })
    assert generated.status_code == 200

    other_headers = auth_headers(client, "other@example.com")
    detail = client.get(f"/api/itinerary/{generated.json()['id']}", headers=other_headers)
    assert detail.status_code == 404


def test_saved_trip_crud(client: TestClient):
    headers = auth_headers(client)

    itinerary = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Chennai",
        "destination": "Goa",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-23",
        "budget": 30000,
        "travelers": 2,
    }).json()

    created = client.post("/api/trips", headers=headers, json={
        "title": "Goa Winter Break",
        "destination": "Goa",
        "trip_date": "2026-12-20",
        "itinerary_id": itinerary["id"],
    })
    assert created.status_code == 201
    trip_id = created.json()["id"]

    detail = client.get(f"/api/trips/{trip_id}", headers=headers)
    assert detail.status_code == 200

    updated = client.put(f"/api/trips/{trip_id}", headers=headers, json={
        "title": "Goa Family Vacation",
        "trip_date": "2026-12-21",
    })
    assert updated.status_code == 200
    assert updated.json()["title"] == "Goa Family Vacation"

    listed = client.get("/api/trips", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    deleted = client.delete(f"/api/trips/{trip_id}", headers=headers)
    assert deleted.status_code == 200


def test_saved_trip_validation_and_missing_reference(client: TestClient):
    headers = auth_headers(client)

    invalid = client.post("/api/trips", headers=headers, json={
        "title": "",
        "itinerary_id": 0,
    })
    assert invalid.status_code == 422

    missing = client.post("/api/trips", headers=headers, json={
        "title": "Missing Itinerary",
        "itinerary_id": 999,
    })
    assert missing.status_code == 404
