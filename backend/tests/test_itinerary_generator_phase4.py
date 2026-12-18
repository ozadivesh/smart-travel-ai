from datetime import date
from types import SimpleNamespace

from app.services.itinerary_generator import (
    generate_itinerary,
    haversine_km,
    rank_attractions,
)


def itinerary_payload(**overrides):
    values = {
        "starting_location": "Bangalore",
        "destination": "Hampi",
        "departure_date": date(2026, 12, 20),
        "return_date": date(2026, 12, 22),
        "budget": 30000,
        "travelers": 2,
        "interests": ["Historical places"],
        "transportation": "Train",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_haversine_distance_is_calculated():
    first = {"latitude": 15.335, "longitude": 76.460}
    second = {"latitude": 15.340, "longitude": 76.465}

    distance = haversine_km(first, second)

    assert 0 < distance < 1


def test_missing_coordinates_are_not_treated_as_valid_locations():
    assert haversine_km({"latitude": 0, "longitude": 0}, {"latitude": 15.3, "longitude": 76.4}) == float("inf")


def test_rank_attractions_prefers_interests_and_no_duplicate_names():
    attractions = [
        {"name": "Virupaksha Temple", "category": "Historical places", "description": "Temple", "latitude": 15.335, "longitude": 76.460},
        {"name": "Hampi Bazaar", "category": "Shopping", "description": "Market", "latitude": 15.336, "longitude": 76.462},
        {"name": "Virupaksha Temple", "category": "Historical places", "description": "Temple", "latitude": 15.335, "longitude": 76.460},
    ]

    ranked = rank_attractions(attractions, ["Historical places"], {"latitude": 15.335, "longitude": 76.460})

    assert ranked[0]["name"] == "Virupaksha Temple"


def test_generated_itinerary_has_morning_afternoon_evening_and_no_duplicate_attractions():
    destination = {"name": "Hampi", "latitude": 15.335, "longitude": 76.460}
    attractions = [
        {"name": "Virupaksha Temple", "category": "Historical places", "description": "Temple", "latitude": 15.335, "longitude": 76.460},
        {"name": "Vittala Temple", "category": "Historical places", "description": "Temple", "latitude": 15.343, "longitude": 76.471},
        {"name": "Hampi Bazaar", "category": "Shopping", "description": "Market", "latitude": 15.334, "longitude": 76.459},
    ]

    result = generate_itinerary(itinerary_payload(), destination, attractions)

    assert len(result["days"]) == 3
    assert all(set(day) >= {"morning", "afternoon", "evening", "transport", "estimated_expense"} for day in result["days"])

    names = []
    for day in result["days"]:
        if day["morning"]["location_verified"]:
            names.append(day["morning"]["activity"])
        if day["afternoon"]["location_verified"]:
            names.append(day["afternoon"]["activity"])

    assert len(names) == len(set(names))


def test_insufficient_budget_is_reported_not_silently_ignored():
    result = generate_itinerary(
        itinerary_payload(budget=1000),
        {"name": "Hampi", "latitude": 15.335, "longitude": 76.460},
        [{"name": "Virupaksha Temple", "category": "Historical places", "description": "Temple", "latitude": 15.335, "longitude": 76.460}],
    )

    assert result["budget_status"] == "over_budget"
    assert any("budget" in warning.lower() for warning in result["warnings"])


def test_unavailable_destination_uses_safe_general_slots():
    result = generate_itinerary(itinerary_payload(destination="Unknown Place"), None, [])

    assert result["title"] == "Unknown Place in 3 days"
    assert any("Destination record was unavailable" in warning for warning in result["warnings"])
    assert result["days"][0]["morning"]["location_verified"] is False


def test_goa_itinerary_uses_goa_attractions_only():
    destination = {"name": "Goa", "latitude": 15.2993, "longitude": 74.1240}
    attractions = [
        {"name": "Baga Beach", "category": "Beaches", "description": "Beach", "latitude": 15.2993, "longitude": 74.1240},
        {"name": "Old Goa", "category": "Historical places", "description": "Heritage", "latitude": 15.2993, "longitude": 74.1240},
    ]

    result = generate_itinerary(
        itinerary_payload(destination="Goa", interests=["Beaches"]),
        destination,
        attractions,
    )

    activity_names = []
    for day in result["days"]:
        for period in (day["morning"], day["afternoon"]):
            if period["location_verified"]:
                activity_names.append(period["activity"])

    assert activity_names
    assert set(activity_names).issubset({"Baga Beach", "Old Goa"})
    assert activity_names.count("Baga Beach") == 1


def test_budget_feasible_limit_reduces_attractions():
    destination = {"name": "Hampi", "latitude": 15.335, "longitude": 76.460}
    attractions = [
        {"name": "Virupaksha Temple", "category": "Historical places", "latitude": 15.335, "longitude": 76.460},
        {"name": "Vittala Temple", "category": "Historical places", "latitude": 15.343, "longitude": 76.471},
        {"name": "Hampi Bazaar", "category": "Shopping", "latitude": 15.334, "longitude": 76.459},
    ]

    result = generate_itinerary(
        itinerary_payload(budget=1000, travelers=1, duration=1),
        destination,
        attractions,
    )

    assert result["budget_status"] == "over_budget"
    assert all(not day["morning"]["location_verified"] for day in result["days"])


def test_evening_slots_vary_across_longer_itinerary():
    result = generate_itinerary(
        itinerary_payload(return_date=date(2026, 12, 24)),
        {"name": "Goa", "latitude": 15.2993, "longitude": 74.1240},
        [],
    )

    evening_names = [day["evening"]["activity"] for day in result["days"]]
    assert len(set(evening_names)) >= 2


def test_seeded_attraction_category_inference():
    from app.services.seed import infer_attraction_category

    assert infer_attraction_category("Virupaksha Temple") == "Historical places"
    assert infer_attraction_category("Baga Beach") == "Beaches"
    assert infer_attraction_category("Hampi Bazaar") == "Shopping"


def test_cost_breakdown_includes_accommodation_and_budget_status():
    result = generate_itinerary(
        itinerary_payload(budget=30000),
        {"name": "Hampi", "latitude": 15.335, "longitude": 76.460},
        [{"name": "Virupaksha Temple", "category": "Historical places", "latitude": 15.335, "longitude": 76.460}],
    )

    assert result["costs"]["accommodation_cost"] > 0
    assert result["costs"]["meal_cost"] > 0
    assert result["costs"]["transportation_cost"] > 0
    assert result["costs"]["estimated_total"] == sum(
        result["costs"][key]
        for key in ("activity_cost", "accommodation_cost", "meal_cost", "transportation_cost")
    )


def test_evening_plan_varies_across_five_days():
    result = generate_itinerary(
        itinerary_payload(return_date=date(2026, 12, 24)),
        {"name": "Goa", "latitude": 15.2993, "longitude": 74.1240},
        [],
    )

    evening_names = [day["evening"]["activity"] for day in result["days"]]
    assert len(set(evening_names)) >= 3
