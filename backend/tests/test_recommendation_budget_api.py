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
        "name": "Recommendation User",
        "email": "recommend@example.com",
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_personalized_recommendations(client: TestClient):
    headers = auth_headers(client)
    response = client.post("/api/recommendations/personalized", headers=headers, json={
        "starting_location": "Visakhapatnam",
        "budget": 20000,
        "duration": 5,
        "travelers": 2,
        "interests": ["Nature", "Adventure"],
        "travel_style": "Adventure",
        "limit": 3,
    })

    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) <= 3
    assert data["results"][0]["score"] >= 0
    assert data["user"]["name"] == "Recommendation User"


def test_public_recommendations_and_validation(client: TestClient):
    response = client.post("/api/recommendations", json={
        "starting_location": "Hyderabad",
        "budget": 15000,
        "duration": 4,
        "travelers": 1,
        "interests": ["Historical places"],
        "travel_style": "Balanced",
        "limit": 5,
    })
    assert response.status_code == 200
    assert "results" in response.json()

    invalid = client.post("/api/recommendations", json={
        "starting_location": "Hyderabad",
        "budget": 0,
        "duration": 31,
        "travelers": 21,
        "interests": [],
    })
    assert invalid.status_code == 422


def test_budget_estimate_and_missing_destination(client: TestClient):
    response = client.post("/api/budget/estimate", json={
        "destination": "Hampi",
        "budget": 30000,
        "duration": 5,
        "travelers": 3,
    })

    assert response.status_code == 200
    data = response.json()
    assert data["destination"] == "Hampi"
    assert data["total"] > 0
    assert data["per_person"] > 0
    assert data["daily"] > 0
    assert set(data["breakdown"])

    missing = client.post("/api/budget/estimate", json={
        "destination": "Unknown Place",
        "budget": 30000,
        "duration": 5,
        "travelers": 3,
    })
    assert missing.status_code == 404


def test_budget_validation(client: TestClient):
    response = client.post("/api/budget/estimate", json={
        "destination": "Hampi",
        "budget": -1,
        "duration": 0,
        "travelers": 0,
    })
    assert response.status_code == 422
