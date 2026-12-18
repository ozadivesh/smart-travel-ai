from datetime import date
from typing import List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class RecommendationRequest(BaseModel):
    starting_location: str
    budget: float = Field(gt=0)
    duration: int = Field(default=4, ge=1, le=30)
    travelers: int = Field(default=1, ge=1, le=20)
    interests: List[str] = Field(default_factory=list)
    travel_style: str = "Balanced"
    weather: str = "Any"
    limit: int = Field(default=5, ge=1, le=20)

class BudgetRequest(BaseModel):
    destination: str = Field(min_length=2, max_length=180)
    budget: float = Field(gt=0)
    duration: int = Field(ge=1, le=30)
    travelers: int = Field(ge=1, le=20)

class ItineraryRequest(BaseModel):
    starting_location: str = Field(min_length=2, max_length=255)
    destination: str = Field(min_length=2, max_length=180)
    departure_date: date
    return_date: date
    budget: float = Field(gt=0)
    travelers: int = Field(ge=1, le=20)
    interests: List[str] = Field(default_factory=list)
    transportation: str = Field(default="Mixed", max_length=100)

class DestinationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    country: str = Field(default="", max_length=100)
    region: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=5000)
    image_url: str = Field(default="", max_length=2000)
    interests: str = Field(default="", max_length=1000)
    estimated_cost: float = Field(default=0, ge=0)
    best_time: str = Field(default="", max_length=180)
    latitude: float = Field(default=0, ge=-90, le=90)
    longitude: float = Field(default=0, ge=-180, le=180)
    rating: float = Field(default=4.5, ge=0, le=5)


class DestinationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    country: Optional[str] = Field(default=None, max_length=100)
    region: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=5000)
    image_url: Optional[str] = Field(default=None, max_length=2000)
    interests: Optional[str] = Field(default=None, max_length=1000)
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    best_time: Optional[str] = Field(default=None, max_length=180)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    rating: Optional[float] = Field(default=None, ge=0, le=5)

class ItineraryUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    destination: Optional[str] = Field(default=None, min_length=2, max_length=180)
    start: Optional[str] = Field(default=None, max_length=255)
    duration: Optional[int] = Field(default=None, ge=1, le=30)
    travelers: Optional[int] = Field(default=None, ge=1, le=20)
    budget: Optional[float] = Field(default=None, gt=0)
    transportation: Optional[str] = Field(default=None, max_length=100)
    interests: Optional[List[str]] = None
    days: Optional[List[dict]] = None
    model_config = {"extra": "allow"}


class SavedTripCreate(BaseModel):
    title: str = Field(default="My trip", min_length=1, max_length=255)
    destination: str = Field(default="", max_length=255)
    trip_date: str = Field(default="", max_length=100)
    itinerary_id: Optional[int] = Field(default=None, ge=1)


class SavedTripUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    destination: Optional[str] = Field(default=None, max_length=255)
    trip_date: Optional[str] = Field(default=None, max_length=100)
    itinerary_id: Optional[int] = Field(default=None, ge=1)

InteractionType = Literal["view", "click", "save", "rating", "completed_trip"]


class InteractionCreate(BaseModel):
    destination_id: int = Field(ge=1)
    interaction_type: InteractionType
    value: Optional[float] = None


class InteractionUpdate(BaseModel):
    value: float = Field(ge=0)
