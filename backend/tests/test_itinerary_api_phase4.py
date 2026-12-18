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


def auth_headers(client: TestClient):
    response = client.post("/api/auth/register", json={
        "name": "Itinerary Planner",
        "email": "planner@example.com",
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_api_generates_structured_database_backed_itinerary(client: TestClient):
    headers = auth_headers(client)

    response = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-22",
        "budget": 30000,
        "travelers": 2,
        "interests": ["Historical places", "Nature"],
        "transportation": "Train",
    })

    assert response.status_code == 200
    data = response.json()
    assert data["duration"] == 3
    assert len(data["days"]) == 3
    assert "costs" in data
    assert data["costs"]["estimated_total"] > 0
    assert data["ml_destination_ranking"]["used"] is True


def test_api_rejects_invalid_dates_and_budget(client: TestClient):
    headers = auth_headers(client)

    invalid_dates = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": "2026-12-22",
        "return_date": "2026-12-20",
        "budget": 30000,
        "travelers": 2,
    })
    assert invalid_dates.status_code == 422

    invalid_budget = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-22",
        "budget": 0,
        "travelers": 2,
    })
    assert invalid_budget.status_code == 422


def test_generated_itinerary_can_be_retrieved_and_deleted(client: TestClient):
    headers = auth_headers(client)

    generated = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Chennai",
        "destination": "Goa",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-21",
        "budget": 25000,
        "travelers": 2,
        "interests": ["Beaches"],
        "transportation": "Bus",
    })
    assert generated.status_code == 200

    itinerary_id = generated.json()["id"]
    retrieved = client.get(f"/api/itinerary/{itinerary_id}", headers=headers)
    assert retrieved.status_code == 200
    assert retrieved.json()["destination"] == "Goa"

    deleted = client.delete(f"/api/itinerary/{itinerary_id}", headers=headers)
    assert deleted.status_code == 200


def test_custom_destination_handles_missing_database_data(client: TestClient):
    headers = auth_headers(client)

    response = client.post("/api/itinerary/generate", headers=headers, json={
        "starting_location": "Hyderabad",
        "destination": "Custom Valley",
        "departure_date": "2026-12-20",
        "return_date": "2026-12-22",
        "budget": 1000,
        "travelers": 1,
        "interests": ["Nature"],
    })

    assert response.status_code == 200
    data = response.json()
    assert data["budget_status"] == "over_budget"
    assert any("Destination record was unavailable" in warning for warning in data["warnings"])
