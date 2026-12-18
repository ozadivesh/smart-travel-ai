from sqlalchemy import create_engine, inspect, text

from app.database.database import migrate_interaction_schema


def test_legacy_interaction_table_is_migrated_safely(tmp_path):
    database_path = tmp_path / "legacy.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})

    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE user_destination_interactions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                destination_id INTEGER,
                interaction_type VARCHAR(50),
                timestamp DATETIME
            )
        """))
        connection.execute(text("""
            INSERT INTO user_destination_interactions
            (id, user_id, destination_id, interaction_type, timestamp)
            VALUES (1, 7, 3, 'rating', '2026-12-18 12:00:00')
        """))

    migrate_interaction_schema(engine)

    column_names = {
        column["name"]
        for column in inspect(engine).get_columns("user_destination_interactions")
    }
    assert {"value", "created_at", "updated_at"}.issubset(column_names)

    with engine.connect() as connection:
        row = connection.execute(text("""
            SELECT id, created_at, updated_at
            FROM user_destination_interactions
            WHERE id = 1
        """)).mappings().one()
        assert row["created_at"] is not None
        assert row["updated_at"] is not None

    migrate_interaction_schema(engine)
