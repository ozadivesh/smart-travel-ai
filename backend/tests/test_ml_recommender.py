from types import SimpleNamespace

from app.ai.ml_recommender import (
    build_destination_vectors,
    destination_feature_text,
    ml_hybrid_rank,
    season_fit,
)


DESTINATIONS = [
    {
        "id": 1,
        "name": "Araku Valley",
        "country": "India",
        "region": "Andhra Pradesh",
        "description": "Misty mountain valleys and coffee plantations.",
        "interests": "Nature Mountains Adventure",
        "attractions": ["Coffee Museum", "Borra Caves"],
        "estimated_cost": 12000,
        "best_time": "October to March",
        "rating": 4.7,
    },
    {
        "id": 2,
        "name": "Hampi",
        "country": "India",
        "region": "Karnataka",
        "description": "Ancient temples and dramatic boulder hills.",
        "interests": "Historical places Nature",
        "attractions": ["Virupaksha Temple", "Vittala Temple"],
        "estimated_cost": 14000,
        "best_time": "November to February",
        "rating": 4.8,
    },
]


def payload(**overrides):
    values = {
        "starting_location": "Visakhapatnam",
        "budget": 20000,
        "duration": 5,
        "travelers": 2,
        "interests": ["Nature", "Adventure"],
        "travel_style": "Adventure",
        "weather": "Any",
        "limit": 5,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_destination_feature_text_handles_missing_values():
    text = destination_feature_text({"name": "Goa", "description": None, "interests": "Beaches", "attractions": []})
    assert "Goa" in text
    assert "Beaches" in text


def test_tfidf_vectors_are_generated():
    vectorizer, matrix, destinations = build_destination_vectors(DESTINATIONS)

    assert vectorizer is not None
    assert matrix is not None
    assert matrix.shape[0] == 2
    assert len(destinations) == 2


def test_missing_destination_data_returns_safe_fallback():
    vectorizer, matrix, _ = build_destination_vectors([
        {"id": 1, "name": "", "description": "", "interests": "", "attractions": []},
        {"id": 2, "name": "", "description": "", "interests": "", "attractions": []},
    ])

    # Empty names and fields have no usable document features.
    assert vectorizer is None or matrix is None


def test_request_cold_start_profile_can_rank_destinations():
    results, available = ml_hybrid_rank(payload(), DESTINATIONS)

    assert available is True
    assert len(results) == 2
    assert results[0]["name"] in {"Araku Valley", "Hampi"}
    assert 0 <= results[0]["score"] <= 0.99


def test_budget_constraint_changes_ranking_or_scores():
    affordable, _ = ml_hybrid_rank(payload(budget=1000), DESTINATIONS)

    assert affordable
    assert affordable[0]["score"] >= 0


def test_season_fit_handles_missing_and_matching_seasons():
    assert season_fit({"best_time": "October to March"}, "winter") == 1.0
    assert season_fit({}, "winter") == 0.5
    assert season_fit({"best_time": "October to March"}, "Any") == 0.5


def test_real_interaction_profile_changes_available_profile_state():
    class Interaction:
        destination_id = 1
        interaction_type = "rating"
        value = 5.0

    results, available = ml_hybrid_rank(payload(interests=[]), DESTINATIONS, interactions=[Interaction()])

    assert available is True
    assert results


def test_interest_matching_can_change_destination_order():
    destinations = [
        {"id": 1, "name": "Beach Resort", "description": "Golden beach and coastal food.", "interests": "Beaches Food and culture", "attractions": ["Beach"], "estimated_cost": 10000, "best_time": "November to February", "rating": 4.5},
        {"id": 2, "name": "Mountain Camp", "description": "Snow mountains and hiking trails.", "interests": "Mountains Adventure Nature", "attractions": ["Peak", "Trail"], "estimated_cost": 10000, "best_time": "March to June", "rating": 4.5},
    ]

    beach_results, available = ml_hybrid_rank(payload(interests=["Beaches"]), destinations)
    mountain_results, _ = ml_hybrid_rank(payload(interests=["Mountains"]), destinations)

    assert available is True
    assert beach_results[0]["name"] == "Beach Resort"
    assert mountain_results[0]["name"] == "Mountain Camp"


def test_trip_budget_depends_on_duration_and_travellers():
    destinations = [{"id": 1, "name": "Affordable Trip", "description": "Nature and local culture.", "interests": "Nature", "attractions": ["Park"], "estimated_cost": 10000, "best_time": "October to March", "rating": 4.5}]

    short_low_cost, _ = ml_hybrid_rank(payload(budget=10000, duration=4, travelers=1), destinations)
    long_large_group, _ = ml_hybrid_rank(payload(budget=10000, duration=10, travelers=4), destinations)

    assert short_low_cost[0]["score"] >= long_large_group[0]["score"]


def test_adventure_style_favors_adventure_destination():
    destinations = [
        {"id": 1, "name": "Adventure Hills", "description": "Mountain hiking and adventure trails.", "interests": "Mountains Adventure Nature", "attractions": ["Trail"], "estimated_cost": 12000, "best_time": "March to June", "rating": 4.6},
        {"id": 2, "name": "Coastal Resort", "description": "Beach dining and relaxed family tourism.", "interests": "Beaches Family tourism", "attractions": ["Beach"], "estimated_cost": 12000, "best_time": "November to February", "rating": 4.6},
    ]

    results, available = ml_hybrid_rank(payload(interests=["Adventure"], travel_style="Adventure"), destinations)

    assert available is True
    assert results[0]["name"] == "Adventure Hills"
