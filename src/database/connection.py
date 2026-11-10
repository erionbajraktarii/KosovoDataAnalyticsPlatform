"""Ben lidhjen python me SQL"""
from functools import lru_cache
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine

from config import settings

@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Ktheje nje engine te SQLAlchemy per databazen e KosovoAnalytics

    Nuk ka username apo password te japur apo t kerkum, SQLAlchemy perdor Windows Authenticator
    """
    url = URL.create(
        "mssql+pyodbc",
        host=settings.DB_SERVER,
        database=settings.DB_NAME,
        query={
            "driver": settings.DB_DRIVER,
            "TrustServerCertificate": settings.DB_TRUST_SERVER_CERTIFICATE,
        },
    )
    # fast_executemany speeds up bulk inserts from pandas later on.
    return create_engine(url, fast_executemany=True)


def test_connection() -> None:
    """Connect, then print the server, database and project schemas."""
    engine = get_engine()
    with engine.connect() as conn:
        server, database = conn.execute(text("SELECT @@SERVERNAME, DB_NAME()")).one()
        schemas = conn.execute(
            text(
                "SELECT name FROM sys.schemas "
                "WHERE name IN ('bronze', 'silver', 'gold', 'audit') ORDER BY name"
            )
        ).scalars().all()
    print(f"Connected to server: {server}")
    print(f"Database:            {database}")
    print(f"Project schemas:     {', '.join(schemas) if schemas else 'NONE FOUND'}")


if __name__ == "__main__":
    test_connection()