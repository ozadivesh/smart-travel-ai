"""Database-backed, personalized itinerary generation helpers."""

import math
from datetime import timedelta
from typing import Iterable, Sequence


ACTIVITY_COST_PER_PERSON = 250.0
MEAL_COST_PER_PERSON = 500.0
DAILY_TRANSPORT_COST = 600.0
ACCOMMODATION_COST_PER_PERSON_PER_NIGHT = 700.0


FREE_MORNING_SLOTS = (
    ("Relaxed breakfast and a local exploration walk", "Meal and exploration", "1 hour"),
    ("Rest, breakfast, and time to review the day's route", "Meal and planning", "1 hour"),
    ("Slow morning for local shopping or an unplanned stroll", "Leisure", "1–2 hours"),
    ("Breakfast and preparation for the next nearby destination", "Meal and planning", "1 hour"),
)

FREE_AFTERNOON_SLOTS = (
    ("Explore local dining streets and nearby leisure areas", "Leisure and dining", "2 hours"),
    ("Flexible afternoon for local markets or scenic downtime", "Leisure", "2 hours"),
    ("Return to accommodation for rest before an evening outing", "Rest", "2 hours"),
    ("Local café break and relaxed neighborhood exploration", "Dining and leisure", "2 hours"),
)

EVENING_SLOTS = (
    ("Local dinner and accommodation rest", "Meal and rest", "2 hours"),
    ("Local dinner followed by a relaxed evening at the accommodation", "Dining and rest", "2 hours"),
    ("Dinner at a local restaurant and review of the next day's plan", "Dining and planning", "2 hours"),
    ("Casual evening walk near the stay followed by dinner", "Leisure and dining", "2 hours"),
    ("Local cuisine tasting and a quiet evening at the accommodation", "Dining and rest", "2 hours"),
)


def haversine_km(first: dict, second: dict) -> float:
    """Calculate approximate distance in kilometers using coordinates."""
    try:
        lat1 = float(first["latitude"])
        lon1 = float(first["longitude"])
        lat2 = float(second["latitude"])
        lon2 = float(second["longitude"])
    except (KeyError, TypeError, ValueError):
        return float("inf")

    if lat1 == 0 and lon1 == 0:
        return float("inf")
    if lat2 == 0 and lon2 == 0:
        return float("inf")

    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))


def attraction_interest_score(attraction: dict, interests: Iterable[str]) -> float:
    normalized_interests = {
        str(value).strip().lower()
        for value in (interests or [])
        if str(value).strip()
    }
    if not normalized_interests:
        return 0.0

    searchable = " ".join(
        str(attraction.get(key, "") or "").lower()
        for key in ("name", "description", "category")
    )

    score = 0.0
    for interest in normalized_interests:
        if interest in searchable:
            score += 2.0
        elif any(term in searchable for term in interest.split() if len(term) >= 4):
            score += 1.0
    return score


def order_attractions_by_proximity(attractions: Sequence[dict], destination: dict) -> list:
    """Rank attractions by interest fit, then greedily order by destination proximity."""
    if not attractions:
        return []

    anchor = {
        "latitude": destination.get("latitude", 0),
        "longitude": destination.get("longitude", 0),
    }

    remaining = [dict(attraction) for attraction in attractions]
    ordered = []
    current = anchor

    while remaining:
        remaining.sort(
            key=lambda attraction: (
                haversine_km(current, attraction),
                str(attraction.get("name", "")),
            )
        )
        selected = remaining.pop(0)
        ordered.append(selected)
        current = {
            "latitude": selected.get("latitude", 0),
            "longitude": selected.get("longitude", 0),
        }

    return ordered


def rank_attractions(attractions: Sequence[dict], interests: Sequence[str], destination: dict) -> list:
    """Prefer interests and then use geographic proximity to arrange visits."""
    if not attractions:
        return []

    scored = []
    for attraction in attractions:
        item = dict(attraction)
        item["interest_score"] = attraction_interest_score(item, interests)
        scored.append(item)

    scored.sort(key=lambda item: (-item["interest_score"], str(item.get("name", ""))))

    groups = {}
    for item in scored:
        groups.setdefault(item["interest_score"], []).append(item)

    ordered = []
    for interest_score in sorted(groups, reverse=True):
        ordered.extend(order_attractions_by_proximity(groups[interest_score], destination))
    return ordered


def estimate_itinerary_cost(duration: int, travelers: int, attraction_count: int) -> dict:
    activity_cost = ACTIVITY_COST_PER_PERSON * travelers * attraction_count
    transport_cost = DAILY_TRANSPORT_COST * duration
    meal_cost = MEAL_COST_PER_PERSON * travelers * duration
    accommodation_cost = ACCOMMODATION_COST_PER_PERSON_PER_NIGHT * travelers * duration
    estimated_total = activity_cost + transport_cost + meal_cost + accommodation_cost

    return {
        "activity_cost": round(activity_cost, 2),
        "transportation_cost": round(transport_cost, 2),
        "meal_cost": round(meal_cost, 2),
        "accommodation_cost": round(accommodation_cost, 2),
        "estimated_total": round(estimated_total, 2),
        "per_person": round(estimated_total / travelers, 2) if travelers else 0.0,
        "daily": round(estimated_total / duration, 2) if duration else 0.0,
    }


def select_budget_feasible_attractions(attractions: Sequence[dict], duration: int, travelers: int, budget: float) -> list:
    """Keep ranked attractions only when their estimated activity cost is affordable."""
    selected = []
    for attraction in attractions:
        candidate_count = len(selected) + 1
        estimated = estimate_itinerary_cost(duration, travelers, candidate_count)
        if estimated["estimated_total"] <= budget:
            selected.append(attraction)
        else:
            break
    return selected


def generate_itinerary(payload, destination: dict | None, attractions: Sequence[dict]) -> dict:
    """Generate a structured itinerary using database attractions without duplicate visits."""
    duration = (payload.return_date - payload.departure_date).days + 1
    destination_name = payload.destination.strip()

    attraction_source = [dict(attraction) for attraction in (attractions or [])]
    destination_context = destination or {
        "name": destination_name,
        "latitude": 0,
        "longitude": 0,
    }

    ranked_attractions = rank_attractions(attraction_source, payload.interests, destination_context)

    # One useful activity maximum per morning/afternoon slot per day.
    unique_attractions = []
    seen_names = set()
    for attraction in ranked_attractions:
        name = str(attraction.get("name", "")).strip()
        if name and name.lower() not in seen_names:
            seen_names.add(name.lower())
            unique_attractions.append(attraction)

    unique_attractions = select_budget_feasible_attractions(
        unique_attractions,
        duration,
        payload.travelers,
        payload.budget,
    )

    days = []
    attraction_index = 0
    for day_number in range(1, duration + 1):
        date = payload.departure_date + timedelta(days=day_number - 1)
        morning = None
        afternoon = None
        evening = None

        if attraction_index < len(unique_attractions):
            morning = unique_attractions[attraction_index]
            attraction_index += 1
        if attraction_index < len(unique_attractions):
            afternoon = unique_attractions[attraction_index]
            attraction_index += 1

        morning_data = {
            "activity": morning["name"] if morning else FREE_MORNING_SLOTS[(day_number - 1) % len(FREE_MORNING_SLOTS)][0],
            "type": morning.get("category", "Sightseeing") if morning else FREE_MORNING_SLOTS[(day_number - 1) % len(FREE_MORNING_SLOTS)][1],
            "duration": "2–3 hours" if morning else FREE_MORNING_SLOTS[(day_number - 1) % len(FREE_MORNING_SLOTS)][2],
            "estimated_cost": round(ACTIVITY_COST_PER_PERSON * payload.travelers, 2) if morning else 0.0,
            "location_verified": bool(morning),
        }
        afternoon_data = {
            "activity": afternoon["name"] if afternoon else FREE_AFTERNOON_SLOTS[(day_number - 1) % len(FREE_AFTERNOON_SLOTS)][0],
            "type": afternoon.get("category", "Sightseeing") if afternoon else FREE_AFTERNOON_SLOTS[(day_number - 1) % len(FREE_AFTERNOON_SLOTS)][1],
            "duration": "2–3 hours" if afternoon else FREE_AFTERNOON_SLOTS[(day_number - 1) % len(FREE_AFTERNOON_SLOTS)][2],
            "estimated_cost": round(ACTIVITY_COST_PER_PERSON * payload.travelers, 2) if afternoon else 0.0,
            "location_verified": bool(afternoon),
        }
        evening_slot = EVENING_SLOTS[(day_number - 1) % len(EVENING_SLOTS)]
        evening_data = {
            "activity": evening_slot[0],
            "type": evening_slot[1],
            "duration": evening_slot[2],
            "estimated_cost": round(MEAL_COST_PER_PERSON * payload.travelers, 2),
            "location_verified": False,
        }

        transport_cost = round(DAILY_TRANSPORT_COST, 2)
        accommodation_cost = round(ACCOMMODATION_COST_PER_PERSON_PER_NIGHT * payload.travelers, 2)
        days.append({
            "day": day_number,
            "date": date.isoformat(),
            "morning": morning_data,
            "afternoon": afternoon_data,
            "evening": evening_data,
            "transport": {
                "mode": payload.transportation,
                "estimated_cost": transport_cost,
                "proximity_organized": bool(unique_attractions),
            },
            "accommodation": {
                "estimated_cost": accommodation_cost,
                "type": "Estimated standard accommodation",
            },
            "estimated_expense": round(
                morning_data["estimated_cost"]
                + afternoon_data["estimated_cost"]
                + evening_data["estimated_cost"]
                + transport_cost
                + accommodation_cost,
                2,
            ),
        })

    cost = estimate_itinerary_cost(duration, payload.travelers, attraction_index)
    warnings = []
    if cost["estimated_total"] > payload.budget:
        warnings.append("Estimated itinerary cost exceeds the supplied budget.")
    if not destination:
        warnings.append("Destination record was unavailable; no database attractions could be scheduled.")
    elif not unique_attractions:
        warnings.append("Destination has no attraction records; the itinerary uses general planning slots.")

    return {
        "title": f"{destination_name} in {duration} days",
        "destination": destination_name,
        "start": payload.starting_location,
        "duration": duration,
        "travelers": payload.travelers,
        "budget": payload.budget,
        "transportation": payload.transportation,
        "interests": payload.interests,
        "days": days,
        "costs": cost,
        "budget_status": "within_budget" if cost["estimated_total"] <= payload.budget else "over_budget",
        "warnings": warnings,
        "data_type": "Database-backed estimated planning itinerary; verify opening hours and live prices",
        "opening_hours_verified": False,
    }
