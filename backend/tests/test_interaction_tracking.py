from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import main as main_module
from app.database.database import Base, get_db
from app.models.models import UserDestinationInteraction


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


def auth_headers(client: TestClient, email="interactions@example.com"):
    response = client.post("/api/auth/register", json={
        "name": "Interaction User",
        "email": email,
        "password": "secure123",
    })
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_authenticated_destination_detail_tracks_view(client):
    test_client, testing_session = client
    headers = auth_headers(test_client)

    response = test_client.get("/api/destinations/1", headers=headers)
    assert response.status_code == 200

    response = test_client.get("/api/destinations/1", headers=headers)
    assert response.status_code == 200

    with testing_session() as db:
        views = db.query(UserDestinationInteraction).filter(
            UserDestinationInteraction.destination_id == 1,
            UserDestinationInteraction.interaction_type == "view",
        ).all()
        assert len(views) == 1


def test_click_rating_save_and_completed_interactions(client):
    test_client, testing_session = client
    headers = auth_headers(test_client)

    click = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "click",
    })
    assert click.status_code == 201

    rating = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "rating",
        "value": 4,
    })
    assert rating.status_code == 201

    repeated_rating = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 3,
        "interaction_type": "rating",
        "value": 5,
    })
    assert repeated_rating.status_code == 201
    assert repeated_rating.json()["value"] == 5

    listed = test_client.get("/api/interactions", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    saved = test_client.post("/api/trips", headers=headers, json={
        "title": "Hampi Trip",
        "destination": "Hampi",
        "trip_date": "2026-12-20",
    })
    assert saved.status_code == 201

    completed = test_client.post(f"/api/trips/{saved.json()['id']}/complete", headers=headers)
    assert completed.status_code == 200

    with testing_session() as db:
        interactions = db.query(UserDestinationInteraction).filter(
            UserDestinationInteraction.destination_id == 3,
        ).all()
        types = [interaction.interaction_type for interaction in interactions]
        assert types.count("rating") == 1
        assert "save" in types
        assert "completed_trip" in types


def test_interaction_rating_validation_and_missing_destination(client):
    test_client, _ = client
    headers = auth_headers(test_client)

    invalid_rating = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 1,
        "interaction_type": "rating",
        "value": 6,
    })
    assert invalid_rating.status_code == 422

    missing_destination = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 999,
        "interaction_type": "view",
    })
    assert missing_destination.status_code == 404

    invalid_type = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 1,
        "interaction_type": "like",
    })
    assert invalid_type.status_code == 422


def test_interaction_update_delete_and_filter(client):
    test_client, _ = client
    headers = auth_headers(test_client)

    rating = test_client.post("/api/interactions", headers=headers, json={
        "destination_id": 2,
        "interaction_type": "rating",
        "value": 3,
    }).json()

    updated = test_client.put(
        f"/api/interactions/{rating['id']}",
        headers=headers,
        json={"value": 5},
    )
    assert updated.status_code == 200
    assert updated.json()["value"] == 5

    filtered = test_client.get("/api/interactions", headers=headers, params={"interaction_type": "rating"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    deleted = test_client.delete(f"/api/interactions/{rating['id']}", headers=headers)
    assert deleted.status_code == 200

    empty = test_client.get("/api/interactions", headers=headers)
    assert empty.json() == []


def test_interaction_ownership_isolation(client):
    test_client, _ = client
    owner_headers = auth_headers(test_client, "owner@example.com")
    other_headers = auth_headers(test_client, "other@example.com")

    rating = test_client.post("/api/interactions", headers=owner_headers, json={
        "destination_id": 4,
        "interaction_type": "rating",
        "value": 4,
    }).json()

    denied_update = test_client.put(
        f"/api/interactions/{rating['id']}",
        headers=other_headers,
        json={"value": 2},
    )
    assert denied_update.status_code == 404

    denied_delete = test_client.delete(
        f"/api/interactions/{rating['id']}",
        headers=other_headers,
    )
    assert denied_delete.status_code == 404


def test_unauthenticated_interaction_api_is_rejected(client):
    test_client, _ = client

    response = test_client.post("/api/interactions", json={
        "destination_id": 1,
        "interaction_type": "view",
    })
    assert response.status_code == 401


def test_deleting_saved_trip_removes_save_interaction(client):
    test_client, testing_session = client
    headers = auth_headers(test_client)

    saved = test_client.post("/api/trips", headers=headers, json={
        "title": "Araku Trip",
        "destination": "Araku Valley",
        "trip_date": "2026-12-20",
    })
    assert saved.status_code == 201

    deleted = test_client.delete(f"/api/trips/{saved.json()['id']}", headers=headers)
    assert deleted.status_code == 200

    with testing_session() as db:
        save_count = db.query(UserDestinationInteraction).filter(
            UserDestinationInteraction.interaction_type == "save",
        ).count()
        assert save_count == 0
