from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    preferences = relationship("UserPreferences", back_populates="user", uselist=False)
    trips = relationship("SavedTrip", back_populates="user")
    interactions = relationship("UserDestinationInteraction", back_populates="user", cascade="all, delete-orphan")

class UserPreferences(Base):
    __tablename__ = "user_preferences"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    starting_location = Column(String(255))
    budget = Column(Float)
    interests = Column(Text)
    travel_style = Column(String(100))
    accommodation = Column(String(100))
    user = relationship("User", back_populates="preferences")

class Destination(Base):
    __tablename__ = "destinations"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(180), nullable=False)
    country = Column(String(100))
    region = Column(String(100))
    description = Column(Text)
    image_url = Column(Text)
    interests = Column(Text)
    estimated_cost = Column(Float)
    best_time = Column(String(180))
    latitude = Column(Float)
    longitude = Column(Float)
    rating = Column(Float, default=4.5)
    interactions = relationship("UserDestinationInteraction", back_populates="destination", cascade="all, delete-orphan")

class Attraction(Base):
    __tablename__ = "attractions"
    id = Column(Integer, primary_key=True)
    destination_id = Column(Integer, ForeignKey("destinations.id"))
    name = Column(String(180), nullable=False)
    description = Column(Text)
    category = Column(String(100))
    latitude = Column(Float)
    longitude = Column(Float)

class Itinerary(Base):
    __tablename__ = "itineraries"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    destination_id = Column(Integer, ForeignKey("destinations.id"), nullable=True)
    title = Column(String(255))
    data = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class SavedTrip(Base):
    __tablename__ = "saved_trips"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    itinerary_id = Column(Integer, ForeignKey("itineraries.id"), nullable=True)
    title = Column(String(255))
    destination = Column(String(255))
    trip_date = Column(String(100))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    user = relationship("User", back_populates="trips")

class UserDestinationInteraction(Base):
    __tablename__ = "user_destination_interactions"
    __table_args__ = (
        UniqueConstraint("user_id", "destination_id", "interaction_type", name="uq_user_destination_interaction"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    destination_id = Column(Integer, ForeignKey("destinations.id", ondelete="CASCADE"), nullable=False, index=True)
    interaction_type = Column(String(30), nullable=False, index=True)
    value = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    user = relationship("User", back_populates="interactions")
    destination = relationship("Destination", back_populates="interactions")
