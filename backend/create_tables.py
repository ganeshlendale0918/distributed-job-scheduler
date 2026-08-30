from backend.app.db.base import Base
from backend.app.db.session import engine
from backend.app.models import Job


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    create_tables()
    print("Database tables created successfully.")