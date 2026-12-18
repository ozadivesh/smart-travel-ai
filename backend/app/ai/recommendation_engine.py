DESTINATIONS = [
    {"id": 1, "name":"Araku Valley", "country":"India", "region":"Andhra Pradesh", "description":"Misty mountain valleys, coffee plantations, and waterfalls.", "image_url":"https://images.unsplash.com/photo-1500530855697-b586d89ba3ee", "interests":"Nature Mountains Adventure Wildlife", "estimated_cost":12000, "best_time":"October to March", "latitude":18.3273, "longitude":82.8777, "rating":4.7, "attractions":"Coffee Museum, Borra Caves, Katiki Falls"},
    {"id": 2, "name":"Maredumilli", "country":"India", "region":"Andhra Pradesh", "description":"A peaceful forest destination known for trails and waterfalls.", "image_url":"https://images.unsplash.com/photo-1441974231531-c6227db76b6e", "interests":"Nature Wildlife Adventure Mountains", "estimated_cost":9500, "best_time":"July to February", "latitude":17.6028, "longitude":81.7111, "rating":4.6, "attractions":"Jalatarangini Falls, Manyam Viewpoint, Bamboo Chicken Trail"},
    {"id": 3, "name":"Hampi", "country":"India", "region":"Karnataka", "description":"A UNESCO landscape of ancient temples and dramatic boulder hills.", "image_url":"https://images.unsplash.com/photo-1590050752117-238cb0fb12b1", "interests":"Historical places Nature Adventure Food and culture", "estimated_cost":14000, "best_time":"November to February", "latitude":15.3350, "longitude":76.4600, "rating":4.8, "attractions":"Virupaksha Temple, Vittala Temple, Hampi Bazaar"},
    {"id": 4, "name":"Goa", "country":"India", "region":"Goa", "description":"Golden beaches, Portuguese heritage, nightlife, and coastal cuisine.", "image_url":"https://images.unsplash.com/photo-1512343879784-a960bf40e7f2", "interests":"Beaches Nightlife Food and culture Shopping Family tourism", "estimated_cost":22000, "best_time":"November to February", "latitude":15.2993, "longitude":74.1240, "rating":4.7, "attractions":"Baga Beach, Old Goa, Dudhsagar Falls"},
    {"id": 5, "name":"Manali", "country":"India", "region":"Himachal Pradesh", "description":"Snowy peaks, river valleys, and outdoor mountain adventures.", "image_url":"https://images.unsplash.com/photo-1626621341517-bbf3d9990a23", "interests":"Mountains Adventure Nature Snow", "estimated_cost":26000, "best_time":"March to June", "latitude":32.2396, "longitude":77.1887, "rating":4.7, "attractions":"Solang Valley, Hidimba Temple, Old Manali"},
]


def recommend(payload, destinations=None):
    destination_source = destinations if destinations is not None else DESTINATIONS
    interests = {value.strip().lower() for value in payload.interests if value.strip()}
    results = []

    for destination in destination_source:
        destination_interests = {
            tag.strip().lower()
            for tag in destination.get("interests", "").split()
        }
        exact_matches = [
            interest for interest in interests
            if any(interest == tag or interest in tag for tag in destination_interests)
        ]
        interest_score = len(exact_matches) / max(len(interests), 1)

        estimated_cost = float(destination.get("estimated_cost", 0) or 0)
        if estimated_cost <= 0:
            budget_score = 0.5
        elif estimated_cost <= payload.budget:
            budget_score = 1.0
        else:
            budget_score = max(0.15, payload.budget / estimated_cost)

        duration_fit = 1.0
        if payload.duration >= 7:
            duration_fit = 1.05 if "Adventure".lower() in destination.get("interests", "").lower() else 1.0

        style = payload.travel_style.lower()
        style_bonus = 0
        destination_tags = destination.get("interests", "").lower()
        if style == "adventure" and "adventure" in destination_tags:
            style_bonus = 0.12
        elif style == "relaxed" and any(tag in destination_tags for tag in ("beaches", "nature", "family")):
            style_bonus = 0.12
        elif style == "luxury":
            style_bonus = 0.08 if float(destination.get("rating", 0) or 0) >= 4.6 else 0

        score = min(0.99, 0.35 + interest_score * 0.35 + budget_score * 0.22 + style_bonus)
        score *= duration_fit
        score = min(0.99, score)

        matched_labels = [
            label for label in payload.interests
            if label.strip().lower() in destination.get("interests", "").lower()
        ]
        reason_parts = []
        if matched_labels:
            reason_parts.append(f"matches {', '.join(matched_labels)}")
        if estimated_cost <= payload.budget:
            reason_parts.append("fits your stated budget")
        else:
            reason_parts.append("is above your stated budget")
        reason = f"Recommended because it {' and '.join(reason_parts)}."

        results.append({
            **destination,
            "score": round(score, 3),
            "match_reason": reason,
        })

    results.sort(key=lambda item: (item["score"], float(item.get("rating", 0) or 0)), reverse=True)
    limit = getattr(payload, "limit", 5)
    return results[:limit]


def estimate_budget(destination, budget, duration, travelers):
    estimated_cost = float(destination.get("estimated_cost", 0) or 0)
    duration_adjustment = max(0, duration - 4) * estimated_cost * 0.12
    traveler_adjustment = max(0, travelers - 1) * estimated_cost * 0.18
    total = estimated_cost + duration_adjustment + traveler_adjustment

    transport = round(total * 0.34, 2)
    accommodation = round(total * 0.30, 2)
    food = round(total * 0.18, 2)
    activities = round(total * 0.10, 2)
    shopping = round(total * 0.05, 2)
    miscellaneous = round(total - transport - accommodation - food - activities - shopping, 2)

    return {
        "destination": destination["name"],
        "total": round(total, 2),
        "per_person": round(total / travelers, 2),
        "daily": round(total / duration, 2),
        "breakdown": {
            "Transportation": transport,
            "Accommodation": accommodation,
            "Food": food,
            "Sightseeing & Activities": activities,
            "Shopping": shopping,
            "Miscellaneous": miscellaneous,
        },
        "budget": budget,
        "budget_status": "within_budget" if total <= budget else "over_budget",
        "data_type": "Estimated planning data; not verified live prices",
    }
