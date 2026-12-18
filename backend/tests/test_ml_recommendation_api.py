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
        "name": "ML User",
        "email": "ml@example.com",
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_public_api_returns_tfidf_hybrid_results(client: TestClient):
    response = client.post("/api/recommendations", json={
        "starting_location": "Visakhapatnam",
        "budget": 20000,
        "duration": 5,
        "travelers": 2,
        "interests": ["Nature", "Adventure"],
        "travel_style": "Adventure",
        "weather": "Any",
        "limit": 5,
    })

    assert response.status_code == 200
    data = response.json()
    assert data["fallback_used"] is False
    assert "TF-IDF" in data["method"]
    assert len(data["results"]) == 5
    assert all(0 <= item["score"] <= 0.99 for item in data["results"])


def test_personalized_api_uses_request_preferences_when_history_is_empty(client: TestClient):
    headers = auth_headers(client)

    response = client.post("/api/recommendations/personalized", headers=headers, json={
        "starting_location": "Hyderabad",
        "budget": 16000,
        "duration": 4,
        "travelers": 1,
        "interests": ["Historical places", "Nature"],
        "travel_style": "Balanced",
        "weather": "winter",
        "limit": 3,
    })

    assert response.status_code == 200
    data = response.json()
    assert data["fallback_used"] is False
    assert data["interaction_history_used"] is False
    assert len(data["results"]) == 3


def test_personalized_api_uses_real_recorded_interactions(client: TestClient):
    headers = auth_headers(client)

    click = client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "click",
    })
    assert click.status_code == 201

    rating = client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "rating",
        "value": 5,
    })
    assert rating.status_code == 201

    response = client.post("/api/recommendations/personalized", headers=headers, json={
        "starting_location": "Bangalore",
        "budget": 25000,
        "duration": 6,
        "travelers": 2,
        "interests": ["Nature"],
        "travel_style": "Balanced",
        "weather": "winter",
        "limit": 5,
    })

    assert response.status_code == 200
    data = response.json()
    assert data["fallback_used"] is False
    assert data["interaction_history_used"] is True
