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


def auth_headers(client: TestClient, email="evaluation@example.com"):
    response = client.post("/api/auth/register", json={
        "name": "Evaluation User",
        "email": email,
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_evaluation_reports_no_positive_real_interactions(client: TestClient):
    headers = auth_headers(client)

    response = client.get("/api/ml/evaluation/me?k=5", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["users_evaluated"] == 0
    assert data["precision"] == 0.0
    assert data["recall"] == 0.0
    assert data["f1"] == 0.0
    assert data["ndcg"] == 0.0


def test_evaluation_runs_with_one_real_positive_interaction(client: TestClient):
    headers = auth_headers(client)

    rating = client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "rating",
        "value": 5,
    })
    assert rating.status_code == 201

    response = client.get("/api/ml/evaluation/me?k=5", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["users_evaluated"] == 1
    assert data["k"] == 5
    assert 0 <= data["precision"] <= 1
    assert 0 <= data["recall"] <= 1
    assert 0 <= data["f1"] <= 1
    assert 0 <= data["ndcg"] <= 1


def test_evaluation_requires_authentication(client: TestClient):
    response = client.get("/api/ml/evaluation/me")
    assert response.status_code == 401


def test_evaluation_validates_k(client: TestClient):
    headers = auth_headers(client)

    response = client.get("/api/ml/evaluation/me?k=21", headers=headers)
    assert response.status_code == 422
