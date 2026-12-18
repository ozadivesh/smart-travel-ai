from sqlalchemy.orm import Session

from app.ai.recommendation_engine import DESTINATIONS
from app.models.models import Attraction, Destination


CATEGORY_HINTS = (
    (("beach", "coast", "dudhsagar"), "Beaches"),
    (("temple", "virupaksha", "vittala", "old goa", "heritage"), "Historical places"),
    (("bazaar", "market", "shopping"), "Shopping"),
    (("cave", "falls", "valley", "viewpoint", "nature", "mountain", "trail", "solang"), "Nature Adventure"),
    (("museum", "church", "fort", "bamboo"), "Food and culture"),
)


def infer_attraction_category(name: str) -> str:
    normalized = name.lower()
    for hints, category in CATEGORY_HINTS:
        if any(hint in normalized for hint in hints):
            return category
    return "Sightseeing"


def seed_database(db: Session) -> dict:
    """Seed destinations and their attractions without duplicating existing rows."""
    for item in DESTINATIONS:
        destination = db.query(Destination).filter(Destination.name.ilike(item["name"])).first()
        if not destination:
            destination = Destination(**{
                key: item[key]
                for key in (
                    "name", "country", "region", "description", "image_url",
                    "interests", "estimated_cost", "best_time", "latitude",
                    "longitude", "rating",
                )
            })
            db.add(destination)
            db.flush()

        for attraction_name in item.get("attractions", "").split(","):
            name = attraction_name.strip()
            if not name:
                continue
            existing_attraction = db.query(Attraction).filter_by(
                destination_id=destination.id,
                name=name,
            ).first()
            if existing_attraction:
                existing_attraction.category = infer_attraction_category(name)
                if not existing_attraction.description:
                    existing_attraction.description = f"Popular attraction in {item['name']}."
            else:
                db.add(Attraction(
                    destination_id=destination.id,
                    name=name,
                    description=f"Popular attraction in {item['name']}.",
                    category=infer_attraction_category(name),
                    latitude=item["latitude"],
                    longitude=item["longitude"],
                ))

    db.commit()
    return {
        "destinations": db.query(Destination).count(),
        "attractions": db.query(Attraction).count(),
    }
