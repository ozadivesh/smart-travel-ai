"""Content-based travel recommendation using scikit-learn TF-IDF vectors."""

from typing import Iterable, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


INTERACTION_WEIGHTS = {
    "view": 1.0,
    "click": 2.0,
    "save": 3.0,
    "completed_trip": 4.0,
}


def _as_text(value) -> str:
    if isinstance(value, (list, tuple, set)):
        return " ".join(str(item).strip() for item in value if str(item).strip())
    return str(value).strip() if value is not None else ""


def destination_feature_text(destination: dict) -> str:
    """Build a safe text representation; missing fields contribute no features."""
    parts = (
        destination.get("name"),
        destination.get("country"),
        destination.get("region"),
        destination.get("description"),
        destination.get("interests"),
        destination.get("attractions"),
    )
    return " ".join(_as_text(part) for part in parts if _as_text(part))


def build_destination_vectors(destinations: Iterable[dict]):
    """Fit TF-IDF for the current destination catalog and return matrix/vectorizer."""
    destination_list = list(destinations)
    documents = [destination_feature_text(destination) for destination in destination_list]

    usable_documents = [document for document in documents if document.strip()]
    if not usable_documents:
        return None, None, destination_list

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2),
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(documents)
    return vectorizer, matrix, destination_list


def build_request_profile_text(payload, stored_preferences=None) -> str:
    interests = list(getattr(payload, "interests", []) or [])

    if stored_preferences:
        stored_interests = _as_text(stored_preferences.interests)
        if stored_interests:
            interests.extend(stored_interests.split(","))

    style = _as_text(getattr(payload, "travel_style", "Balanced"))
    if style and style.lower() != "balanced":
        interests.append(style)

    return " ".join(_as_text(item) for item in interests if _as_text(item))


def interaction_weight(interaction_type: str, value: Optional[float]) -> float:
    if interaction_type == "rating":
        if value is None:
            return 0.0
        return max(0.0, float(value) / 5.0)
    return INTERACTION_WEIGHTS.get(interaction_type, 0.0)


def build_user_profile_vector(
    vectorizer,
    destination_matrix,
    destinations,
    interactions,
    payload,
    stored_preferences=None,
):
    """Build a weighted profile from real interaction records, with request fallback."""
    if destination_matrix is None or vectorizer is None:
        return None

    profile_vector = None
    destination_index = {
        destination.get("id"): index
        for index, destination in enumerate(destinations)
        if destination.get("id") is not None
    }

    for interaction in interactions:
        index = destination_index.get(interaction.destination_id)
        if index is None:
            continue
        weight = interaction_weight(interaction.interaction_type, interaction.value)
        if weight <= 0:
            continue

        weighted_vector = destination_matrix[index].toarray() * weight
        profile_vector = weighted_vector if profile_vector is None else profile_vector + weighted_vector

    if profile_vector is not None:
        profile_vector = np.asarray(profile_vector)
        norm = np.linalg.norm(profile_vector)
        if norm > 0:
            profile_vector = profile_vector / norm
        return profile_vector

    profile_text = build_request_profile_text(payload, stored_preferences)
    if not profile_text.strip():
        return None

    return vectorizer.transform([profile_text])


def season_fit(destination: dict, weather: str) -> float:
    """Return a lightweight constraint score without claiming live weather data."""
    if not weather or weather.lower() == "any":
        return 0.5

    best_time = _as_text(destination.get("best_time")).lower()
    if not best_time:
        return 0.5

    weather_normalized = weather.lower()
    season_terms = {
        "winter": ("november", "december", "january", "february", "march", "winter"),
        "summer": ("march", "april", "may", "june", "summer"),
        "monsoon": ("july", "august", "september", "monsoon", "rainy"),
        "spring": ("february", "march", "april", "spring"),
    }
    wanted = season_terms.get(weather_normalized, ())
    if wanted and any(term in best_time for term in wanted):
        return 1.0
    return 0.5


def explicit_interest_fit(destination: dict, interests) -> float:
    user_interests = {
        str(value).strip().lower()
        for value in (interests or [])
        if str(value).strip()
    }
    if not user_interests:
        return 0.5

    destination_text = " ".join(
        str(destination.get(key, "") or "").lower()
        for key in ("name", "description", "interests", "region", "attractions")
    )

    matches = 0
    for interest in user_interests:
        if interest in destination_text:
            matches += 1
        elif any(term in destination_text for term in interest.split() if len(term) >= 4):
            matches += 0.5
    return max(0.0, min(1.0, matches / len(user_interests)))


def duration_fit(destination: dict, duration: int) -> float:
    attractions = destination.get("attractions", [])
    if isinstance(attractions, str):
        attraction_count = len([item for item in attractions.split(",") if item.strip()])
    else:
        attraction_count = len(attractions or [])

    if duration <= 0:
        return 0.0
    if attraction_count <= 0:
        return 0.5
    return max(0.35, min(1.0, duration / max(attraction_count, 1) / 1.5))


def trip_budget_fit(destination: dict, budget: float, duration: int, travelers: int) -> float:
    try:
        estimated_cost = float(destination.get("estimated_cost", 0) or 0)
    except (TypeError, ValueError):
        estimated_cost = 0.0

    if estimated_cost <= 0:
        return 0.5

    estimated_trip_cost = estimated_cost
    estimated_trip_cost *= 1.0 + max(0, duration - 4) * 0.12
    estimated_trip_cost *= 1.0 + max(0, travelers - 1) * 0.18

    if estimated_trip_cost <= budget:
        return 1.0
    return max(0.15, budget / estimated_trip_cost)


def travel_style_fit(destination: dict, travel_style: str) -> float:
    style = str(travel_style or "Balanced").strip().lower()
    if style == "balanced" or not style:
        return 0.5

    destination_text = " ".join(
        str(destination.get(key, "") or "").lower()
        for key in ("description", "interests", "attractions", "region")
    )

    if style == "adventure":
        return 1.0 if "adventure" in destination_text else 0.5
    if style == "relaxed":
        return 1.0 if any(term in destination_text for term in ("beach", "nature", "family", "relax")) else 0.5
    if style == "luxury":
        rating = float(destination.get("rating", 0) or 0)
        return 1.0 if rating >= 4.6 else 0.7
    return 0.5


def ml_hybrid_rank(payload, destinations, interactions=None, stored_preferences=None):
    """Rank current database destinations using TF-IDF/cosine with real constraints."""
    if not destinations:
        return [], False

    vectorizer, destination_matrix, destination_list = build_destination_vectors(destinations)
    if vectorizer is None or destination_matrix is None:
        return [], False

    profile_vector = build_user_profile_vector(
        vectorizer,
        destination_matrix,
        destination_list,
        interactions or [],
        payload,
        stored_preferences,
    )
    if profile_vector is None:
        return [], False

    try:
        similarities = cosine_similarity(profile_vector, destination_matrix)[0]
    except Exception:
        return [], False

    ranked = []
    for index, destination in enumerate(destination_list):
        try:
            rating = float(destination.get("rating", 0) or 0)
        except (TypeError, ValueError):
            rating = 0.0

        rating_fit = max(0.0, min(1.0, rating / 5.0))
        content_similarity = max(0.0, min(1.0, float(similarities[index])))
        weather_fit = season_fit(destination, getattr(payload, "weather", "Any"))
        interest_fit = explicit_interest_fit(destination, getattr(payload, "interests", []))
        duration_fit_value = duration_fit(destination, getattr(payload, "duration", 0))
        trip_budget_fit_value = trip_budget_fit(destination, payload.budget, getattr(payload, "duration", 0), getattr(payload, "travelers", 1))
        style_fit_value = travel_style_fit(destination, getattr(payload, "travel_style", "Balanced"))

        score = (
            0.35 * content_similarity
            + 0.20 * trip_budget_fit_value
            + 0.15 * interest_fit
            + 0.10 * duration_fit_value
            + 0.10 * rating_fit
            + 0.05 * weather_fit
            + 0.05 * style_fit_value
        )

        score = round(max(0.0, min(0.99, score)), 3)
        reasons = []
        if content_similarity >= 0.15:
            reasons.append("features match your preference profile")
        if trip_budget_fit_value >= 0.8:
            reasons.append("fits your budget, duration, and traveller count")
        if interest_fit >= 0.8:
            reasons.append("aligns well with your interests")
        if duration_fit_value >= 0.8:
            reasons.append("suitable for the trip duration")
        if weather_fit >= 0.8:
            reasons.append("matches the selected season")
        if rating_fit >= 0.92:
            reasons.append("has a strong destination rating")
        if style_fit_value >= 0.8:
            reasons.append("matches your preferred travel style")

        reason = "Recommended because " + " and ".join(reasons) + "." if reasons else "Recommended as a content-based destination match."

        ranked.append({
            **destination,
            "score": score,
            "match_reason": reason,
            "ml_method": "TF-IDF cosine similarity with interest, duration, traveller budget, rating, season, and travel style ranking",
        })

    ranked.sort(key=lambda item: (item["score"], float(item.get("rating", 0) or 0)), reverse=True)
    limit = getattr(payload, "limit", 5)
    return ranked[:limit], True
