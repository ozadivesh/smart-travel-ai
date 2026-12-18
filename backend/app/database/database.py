import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./smarttrip.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def migrate_interaction_schema(database_engine=engine):
    """Add missing Phase 1 columns to legacy SQLite interaction tables."""
    if database_engine.url.get_backend_name() != "sqlite":
        return

    inspector = inspect(database_engine)
    if "user_destination_interactions" not in inspector.get_table_names():
        return

    column_names = {column["name"] for column in inspector.get_columns("user_destination_interactions")}

    with database_engine.begin() as connection:
        if "value" not in column_names:
            connection.execute(text("ALTER TABLE user_destination_interactions ADD COLUMN value FLOAT"))
        if "created_at" not in column_names:
            connection.execute(text("ALTER TABLE user_destination_interactions ADD COLUMN created_at DATETIME"))
        if "updated_at" not in column_names:
            connection.execute(text("ALTER TABLE user_destination_interactions ADD COLUMN updated_at DATETIME"))

        refreshed_names = {
            column["name"]
            for column in inspect(database_engine).get_columns("user_destination_interactions")
        }
        if "timestamp" in refreshed_names:
            connection.execute(text("UPDATE user_destination_interactions SET created_at = COALESCE(created_at, timestamp) WHERE timestamp IS NOT NULL"))
            connection.execute(text("UPDATE user_destination_interactions SET updated_at = COALESCE(updated_at, timestamp) WHERE timestamp IS NOT NULL"))

        connection.execute(text("UPDATE user_destination_interactions SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"))
        connection.execute(text("UPDATE user_destination_interactions SET updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP)"))
        connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_user_destination_interaction ON user_destination_interactions (user_id, destination_id, interaction_type)"))
