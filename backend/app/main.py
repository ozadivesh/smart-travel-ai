import json
import os
from contextlib import asynccontextmanager
from datetime import timedelta

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

load_dotenv()

from app.database.database import Base, engine, get_db, migrate_interaction_schema
from app.models.models import Destination, Itinerary, SavedTrip, User, Attraction, UserDestinationInteraction, UserPreferences
from app.schemas.schemas import AuthResponse, BudgetRequest, DestinationCreate, DestinationUpdate, InteractionCreate, InteractionUpdate, ItineraryRequest, ItineraryUpdate, LoginRequest, RecommendationRequest, RegisterRequest, SavedTripCreate, SavedTripUpdate
from app.core.auth import create_token, decode_token, hash_password, verify_password
from app.ai.recommendation_engine import DESTINATIONS, estimate_budget, recommend
from app.ai.ml_recommender import ml_hybrid_rank
from app.ai.evaluation import aggregate_ranking_evaluation, evaluate_ranking
from app.services.seed import seed_database
from app.services.itinerary_generator import generate_itinerary

Base.metadata.create_all(bind=engine)
migrate_interaction_schema(engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    db = next(get_db())
    try:
        seed_database(db)
    finally:
        db.close()
    yield

app = FastAPI(
    title="SmartTrip AI API",
    version="1.0.0",
    description="AI-powered travel planning APIs",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    user_id = decode_token(authorization.split(" ", 1)[1])
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def serialize_destination(destination: Destination, db: Session):
    attractions = db.query(Attraction).filter(Attraction.destination_id == destination.id).all()
    return {
        "id": destination.id,
        "name": destination.name,
        "country": destination.country or "",
        "region": destination.region or "",
        "description": destination.description or "",
        "image_url": destination.image_url or "",
        "interests": destination.interests or "",
        "estimated_cost": destination.estimated_cost or 0,
        "best_time": destination.best_time or "",
        "latitude": destination.latitude or 0,
        "longitude": destination.longitude or 0,
        "rating": destination.rating or 4.5,
        "attractions": [attraction.name for attraction in attractions],
    }

def serialize_interaction(interaction: UserDestinationInteraction):
    return {
        "id": interaction.id,
        "destination_id": interaction.destination_id,
        "interaction_type": interaction.interaction_type,
        "value": interaction.value,
        "created_at": interaction.created_at.isoformat() if interaction.created_at else None,
        "updated_at": interaction.updated_at.isoformat() if interaction.updated_at else None,
    }

def upsert_destination_interaction(db: Session, user_id: int, destination_id: int, interaction_type: str, value=None):
    if interaction_type == "rating":
        if value is None or value < 1 or value > 5:
            raise HTTPException(status_code=422, detail="Rating value must be between 1 and 5")
        stored_value = float(value)
    else:
        stored_value = 1.0

    interaction = db.query(UserDestinationInteraction).filter(
        UserDestinationInteraction.user_id == user_id,
        UserDestinationInteraction.destination_id == destination_id,
        UserDestinationInteraction.interaction_type == interaction_type,
    ).first()

    if interaction:
        interaction.value = stored_value
    else:
        interaction = UserDestinationInteraction(
            user_id=user_id,
            destination_id=destination_id,
            interaction_type=interaction_type,
            value=stored_value,
        )
        db.add(interaction)

    db.commit()
    db.refresh(interaction)
    return interaction

@app.get("/api/health")
def health():
    return {"status":"ok", "app":"SmartTrip AI"}

@app.post("/api/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(name=payload.name, email=email, password_hash=hash_password(payload.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token":create_token(user.id),"user":{"id":user.id,"name":user.name,"email":user.email}}

@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"access_token":create_token(user.id),"user":{"id":user.id,"name":user.name,"email":user.email}}

@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"id":user.id,"name":user.name,"email":user.email}

@app.get("/api/destinations")
def destinations(search: str = "", category: str = "", limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100")
    if offset < 0:
        raise HTTPException(status_code=422, detail="offset cannot be negative")

    query = db.query(Destination)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Destination.name.ilike(term) | Destination.description.ilike(term) | Destination.region.ilike(term))
    if category:
        term = f"%{category.strip()}%"
        query = query.filter(Destination.interests.ilike(term))

    items = query.order_by(Destination.rating.desc(), Destination.name.asc()).offset(offset).limit(limit).all()
    return [serialize_destination(item, db) for item in items]

@app.get("/api/destinations/{destination_id}")
def destination_detail(destination_id: int, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    if destination_id < 1:
        raise HTTPException(status_code=422, detail="destination_id must be positive")
    item = db.query(Destination).filter(Destination.id == destination_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Destination not found")

    if authorization.startswith("Bearer "):
        user_id = decode_token(authorization.split(" ", 1)[1])
        if user_id:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                upsert_destination_interaction(db, user.id, item.id, "view")

    return serialize_destination(item, db)

@app.post("/api/destinations", status_code=201)
def create_destination(payload: DestinationCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    existing = db.query(Destination).filter(Destination.name.ilike(payload.name.strip())).first()
    if existing:
        raise HTTPException(status_code=409, detail="A destination with this name already exists")

    item = Destination(**payload.model_dump())
    item.name = payload.name.strip()
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_destination(item, db)

@app.put("/api/destinations/{destination_id}")
def update_destination(destination_id: int, payload: DestinationUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Destination).filter(Destination.id == destination_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Destination not found")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates:
        name = updates["name"].strip()
        if not name:
            raise HTTPException(status_code=422, detail="name cannot be empty")
        duplicate = db.query(Destination).filter(Destination.id != destination_id, Destination.name.ilike(name)).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="A destination with this name already exists")
        updates["name"] = name

    for key, value in updates.items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return serialize_destination(item, db)

@app.delete("/api/destinations/{destination_id}")
def delete_destination(destination_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = db.query(Destination).filter(Destination.id == destination_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Destination not found")

    db.query(Attraction).filter(Attraction.destination_id == destination_id).delete(synchronize_session=False)
    db.query(Itinerary).filter(Itinerary.destination_id == destination_id).update({Itinerary.destination_id: None}, synchronize_session=False)
    db.query(UserDestinationInteraction).filter(UserDestinationInteraction.destination_id == destination_id).delete(synchronize_session=False)
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": destination_id}

@app.post("/api/recommendations")
def recommendations(payload: RecommendationRequest, db: Session = Depends(get_db)):
    destinations = [serialize_destination(item, db) for item in db.query(Destination).all()]
    if not destinations:
        raise HTTPException(status_code=503, detail="No destinations are available")

    ml_results, ml_available = ml_hybrid_rank(payload, destinations)
    if ml_available:
        return {
            "results": ml_results,
            "method": "Scikit-learn TF-IDF cosine similarity with hybrid constraints",
            "data_type": "Estimated planning data",
            "fallback_used": False,
        }

    return {
        "results": recommend(payload, destinations),
        "method": "Rule-based fallback",
        "data_type": "Estimated planning data",
        "fallback_used": True,
    }

@app.post("/api/recommendations/personalized")
def personalized_recommendations(payload: RecommendationRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    destinations = [serialize_destination(item, db) for item in db.query(Destination).all()]
    if not destinations:
        raise HTTPException(status_code=503, detail="No destinations are available")

    interactions = db.query(UserDestinationInteraction).filter(
        UserDestinationInteraction.user_id == user.id
    ).all()
    preferences = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()

    ml_results, ml_available = ml_hybrid_rank(
        payload,
        destinations,
        interactions=interactions,
        stored_preferences=preferences,
    )
    if ml_available:
        return {
            "results": ml_results,
            "method": "Personalized Scikit-learn TF-IDF cosine similarity with hybrid constraints",
            "user": {"id": user.id, "name": user.name},
            "data_type": "Estimated planning data",
            "fallback_used": False,
            "interaction_history_used": bool(interactions),
        }

    return {
        "results": recommend(payload, destinations),
        "method": "Personalized rule-based fallback",
        "user": {"id": user.id, "name": user.name},
        "data_type": "Estimated planning data",
        "fallback_used": True,
        "interaction_history_used": bool(interactions),
    }

@app.post("/api/budget/estimate")
def budget(payload: BudgetRequest, db: Session = Depends(get_db)):
    item = db.query(Destination).filter(Destination.name.ilike(payload.destination.strip())).first()
    if not item:
        raise HTTPException(status_code=404, detail="Destination not found")
    destination = serialize_destination(item, db)
    return estimate_budget(destination, payload.budget, payload.duration, payload.travelers)

@app.post("/api/itinerary/generate")
def generate(payload: ItineraryRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.return_date < payload.departure_date:
        raise HTTPException(status_code=422, detail="Return date must be on or after departure date")

    duration = (payload.return_date - payload.departure_date).days + 1
    if duration > 30:
        raise HTTPException(status_code=422, detail="Itinerary duration cannot exceed 30 days")

    destination_record = db.query(Destination).filter(Destination.name.ilike(payload.destination.strip())).first()
    destination = serialize_destination(destination_record, db) if destination_record else None

    attractions = []
    if destination_record:
        records = db.query(Attraction).filter(Attraction.destination_id == destination_record.id).all()
        attractions = [
            {
                "id": record.id,
                "name": record.name,
                "description": record.description or "",
                "category": record.category or "Sightseeing",
                "latitude": record.latitude,
                "longitude": record.longitude,
            }
            for record in records
        ]

    ml_available = False
    ml_rank = None
    candidate_destinations = [serialize_destination(item, db) for item in db.query(Destination).all()]
    if candidate_destinations:
        interactions = db.query(UserDestinationInteraction).filter(
            UserDestinationInteraction.user_id == user.id
        ).all()
        preferences = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
        ml_payload = RecommendationRequest(
            starting_location=payload.starting_location,
            budget=payload.budget,
            duration=duration,
            travelers=payload.travelers,
            interests=payload.interests,
            travel_style=preferences.travel_style if preferences and preferences.travel_style else "Balanced",
            weather="Any",
            limit=20,
        )
        ranked, ml_available = ml_hybrid_rank(
            ml_payload,
            candidate_destinations,
            interactions=interactions,
            stored_preferences=preferences,
        )
        if ml_available:
            ml_rank = next(
                (item for item in ranked if item["name"].lower() == payload.destination.strip().lower()),
                None,
            )

    result = generate_itinerary(payload, destination, attractions)
    result["ml_destination_ranking"] = {
        "used": bool(destination and ml_available),
        "destination_match_score": ml_rank["score"] if ml_rank else None,
        "model": "TF-IDF cosine similarity and hybrid constraints" if ml_available else "Rule-based fallback",
    }

    record = Itinerary(
        user_id=user.id,
        destination_id=destination_record.id if destination_record else None,
        title=result["title"],
        data=json.dumps(result),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    result["id"] = record.id

    upsert_destination_interaction(
        db,
        user.id,
        destination_record.id,
        "click",
    ) if destination_record else None

    return result

@app.get("/api/itineraries")
def list_itineraries(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.query(Itinerary).filter(Itinerary.user_id == user.id).order_by(Itinerary.created_at.desc()).all()
    results = []
    for record in records:
        try:
            data = json.loads(record.data)
        except json.JSONDecodeError:
            data = {"title": record.title}
        data["id"] = record.id
        results.append(data)
    return results

@app.get("/api/itinerary/{itinerary_id}")
def get_itinerary(itinerary_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if itinerary_id < 1:
        raise HTTPException(status_code=422, detail="itinerary_id must be positive")
    record = db.query(Itinerary).filter(Itinerary.id == itinerary_id, Itinerary.user_id == user.id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    result = json.loads(record.data)
    result["id"] = record.id
    return result

@app.put("/api/itinerary/{itinerary_id}")
def update_itinerary(itinerary_id: int, payload: ItineraryUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.query(Itinerary).filter(Itinerary.id == itinerary_id, Itinerary.user_id == user.id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Itinerary not found")

    try:
        data = json.loads(record.data)
    except json.JSONDecodeError:
        data = {}

    updates = payload.model_dump(exclude_unset=True)
    data.update(updates)
    if "title" in updates:
        record.title = updates["title"]
    record.data = json.dumps(data)
    db.commit()
    db.refresh(record)
    data["id"] = record.id
    return data

@app.delete("/api/itinerary/{itinerary_id}")
def delete_itinerary(itinerary_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.query(Itinerary).filter(Itinerary.id == itinerary_id, Itinerary.user_id == user.id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    db.delete(record)
    db.commit()
    return {"deleted": True, "id": itinerary_id}

@app.post("/api/trips", status_code=201)
def save_trip(payload: SavedTripCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if payload.itinerary_id:
        itinerary = db.query(Itinerary).filter(Itinerary.id == payload.itinerary_id, Itinerary.user_id == user.id).first()
        if not itinerary:
            raise HTTPException(status_code=404, detail="Referenced itinerary not found")

    trip = SavedTrip(
        user_id=user.id,
        title=payload.title.strip(),
        destination=payload.destination.strip(),
        trip_date=payload.trip_date.strip(),
        itinerary_id=payload.itinerary_id,
    )
    db.add(trip)
    db.commit()
    db.refresh(trip)

    if trip.destination:
        destination = db.query(Destination).filter(Destination.name.ilike(trip.destination)).first()
        if destination:
            upsert_destination_interaction(db, user.id, destination.id, "save")

    return {
        "id": trip.id,
        "title": trip.title,
        "destination": trip.destination,
        "trip_date": trip.trip_date,
        "itinerary_id": trip.itinerary_id,
    }

@app.get("/api/trips")
def trips(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [
        {
            "id": trip.id,
            "title": trip.title,
            "destination": trip.destination,
            "trip_date": trip.trip_date,
            "itinerary_id": trip.itinerary_id,
        }
        for trip in db.query(SavedTrip).filter(SavedTrip.user_id == user.id).order_by(SavedTrip.created_at.desc()).all()
    ]

@app.get("/api/trips/{trip_id}")
def get_trip(trip_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = db.query(SavedTrip).filter(SavedTrip.id == trip_id, SavedTrip.user_id == user.id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Saved trip not found")
    return {
        "id": trip.id,
        "title": trip.title,
        "destination": trip.destination,
        "trip_date": trip.trip_date,
        "itinerary_id": trip.itinerary_id,
    }

@app.put("/api/trips/{trip_id}")
def update_trip(trip_id: int, payload: SavedTripUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = db.query(SavedTrip).filter(SavedTrip.id == trip_id, SavedTrip.user_id == user.id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Saved trip not found")

    updates = payload.model_dump(exclude_unset=True)
    if "itinerary_id" in updates and updates["itinerary_id"] is not None:
        itinerary = db.query(Itinerary).filter(Itinerary.id == updates["itinerary_id"], Itinerary.user_id == user.id).first()
        if not itinerary:
            raise HTTPException(status_code=404, detail="Referenced itinerary not found")

    for key, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(trip, key, value)
    db.commit()
    db.refresh(trip)
    return {
        "id": trip.id,
        "title": trip.title,
        "destination": trip.destination,
        "trip_date": trip.trip_date,
        "itinerary_id": trip.itinerary_id,
    }

@app.delete("/api/trips/{trip_id}")
def delete_trip(trip_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = db.query(SavedTrip).filter(SavedTrip.id == trip_id, SavedTrip.user_id == user.id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Saved trip not found")

    destination_name = trip.destination
    db.delete(trip)
    db.commit()

    if destination_name:
        remaining = db.query(SavedTrip).filter(
            SavedTrip.user_id == user.id,
            SavedTrip.destination.ilike(destination_name),
        ).first()
        if not remaining:
            destination = db.query(Destination).filter(Destination.name.ilike(destination_name)).first()
            if destination:
                db.query(UserDestinationInteraction).filter(
                    UserDestinationInteraction.user_id == user.id,
                    UserDestinationInteraction.destination_id == destination.id,
                    UserDestinationInteraction.interaction_type == "save",
                ).delete(synchronize_session=False)
                db.commit()

    return {"deleted": True, "id": trip_id}

@app.post("/api/trips/{trip_id}/complete")
def complete_trip(trip_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    trip = db.query(SavedTrip).filter(SavedTrip.id == trip_id, SavedTrip.user_id == user.id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Saved trip not found")

    if trip.destination:
        destination = db.query(Destination).filter(Destination.name.ilike(trip.destination)).first()
        if destination:
            upsert_destination_interaction(db, user.id, destination.id, "completed_trip")

    return {"completed": True, "id": trip_id, "destination": trip.destination}

@app.get("/api/weather/{location}")
def weather(location:str):
    if not os.getenv("OPENWEATHER_API_KEY"):
        return {"location":location,"mode":"mock","available":False,"message":"Live weather unavailable. Add OPENWEATHER_API_KEY to enable live forecasts.","temperature":None,"forecast":[]}
    return {"location":location,"available":False,"message":"Live weather integration key detected; provider call is not configured yet."}

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.status_code, "message": exc.detail}},
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"code": 422, "message": "Validation failed", "details": exc.errors()}},
    )

@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={"error": {"code": 409, "message": "The request conflicts with existing database data"}},
    )

@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=500,
        content={"error": {"code": 500, "message": "Database operation failed"}},
    )

@app.post("/api/interactions", status_code=201)
def create_interaction(payload: InteractionCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    destination = db.query(Destination).filter(Destination.id == payload.destination_id).first()
    if not destination:
        raise HTTPException(status_code=404, detail="Destination not found")

    interaction = upsert_destination_interaction(
        db,
        user.id,
        payload.destination_id,
        payload.interaction_type,
        payload.value,
    )
    return serialize_interaction(interaction)


@app.get("/api/interactions")
def list_interactions(interaction_type: str = "", destination_id: int = 0, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    allowed_types = {"view", "click", "save", "rating", "completed_trip"}
    if interaction_type and interaction_type not in allowed_types:
        raise HTTPException(status_code=422, detail="Invalid interaction_type")
    if destination_id < 0:
        raise HTTPException(status_code=422, detail="destination_id cannot be negative")

    query = db.query(UserDestinationInteraction).filter(UserDestinationInteraction.user_id == user.id)
    if interaction_type:
        query = query.filter(UserDestinationInteraction.interaction_type == interaction_type)
    if destination_id:
        query = query.filter(UserDestinationInteraction.destination_id == destination_id)

    interactions = query.order_by(UserDestinationInteraction.updated_at.desc()).all()
    return [serialize_interaction(interaction) for interaction in interactions]


@app.put("/api/interactions/{interaction_id}")
def update_interaction(interaction_id: int, payload: InteractionUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interaction = db.query(UserDestinationInteraction).filter(
        UserDestinationInteraction.id == interaction_id,
        UserDestinationInteraction.user_id == user.id,
    ).first()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")

    if interaction.interaction_type == "rating" and not (1 <= payload.value <= 5):
        raise HTTPException(status_code=422, detail="Rating value must be between 1 and 5")

    interaction.value = float(payload.value)
    db.commit()
    db.refresh(interaction)
    return serialize_interaction(interaction)


@app.delete("/api/interactions/{interaction_id}")
def delete_interaction(interaction_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interaction = db.query(UserDestinationInteraction).filter(
        UserDestinationInteraction.id == interaction_id,
        UserDestinationInteraction.user_id == user.id,
    ).first()
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")

    db.delete(interaction)
    db.commit()
    return {"deleted": True, "id": interaction_id}

@app.get("/api/ml/evaluation/me")
def evaluate_my_recommendations(k: int = 5, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if k < 1 or k > 20:
        raise HTTPException(status_code=422, detail="k must be between 1 and 20")

    destinations = [serialize_destination(item, db) for item in db.query(Destination).all()]
    interactions = db.query(UserDestinationInteraction).filter(
        UserDestinationInteraction.user_id == user.id
    ).order_by(UserDestinationInteraction.updated_at.desc()).all()

    positive_interactions = []
    for interaction in interactions:
        if interaction.interaction_type in ("save", "completed_trip"):
            positive_interactions.append(interaction)
        elif interaction.interaction_type == "rating" and interaction.value is not None and interaction.value >= 4:
            positive_interactions.append(interaction)

    if not positive_interactions:
        return {
            "users_evaluated": 0,
            "k": k,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "ndcg": 0.0,
            "data_status": "No positive real interactions are available for evaluation.",
        }

    holdout = positive_interactions[0]
    profile_interactions = [item for item in interactions if item.id != holdout.id]
    preferences = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()

    interest_values = []
    if preferences and preferences.interests:
        interest_values = [item.strip() for item in preferences.interests.split(",") if item.strip()]

    payload = RecommendationRequest(
        starting_location=preferences.starting_location if preferences and preferences.starting_location else "",
        budget=preferences.budget if preferences and preferences.budget and preferences.budget > 0 else 20000,
        duration=4,
        travelers=1,
        interests=interest_values,
        travel_style=preferences.travel_style if preferences and preferences.travel_style else "Balanced",
        weather="Any",
        limit=k,
    )

    ranked, ml_available = ml_hybrid_rank(
        payload,
        destinations,
        interactions=profile_interactions,
        stored_preferences=preferences,
    )

    if not ml_available:
        ranked = recommend(payload, destinations)

    result = evaluate_ranking(
        [item["id"] for item in ranked],
        {holdout.destination_id},
        k,
        relevance_grades={holdout.destination_id: 1.0},
    )
    result["users_evaluated"] = 1
    result["data_status"] = "Evaluated using one real positive interaction with a leave-one-out holdout."
    result["model_available"] = ml_available
    return result
