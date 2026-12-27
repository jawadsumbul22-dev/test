from app.database import Base, SessionLocal, engine
from app.seed import seed_database


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
    print("Demo data is ready.")

