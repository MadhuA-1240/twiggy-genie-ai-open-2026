
import json
from pathlib import Path

from database import (
    SessionLocal,
    Restaurant,
    Dish,
    create_tables
)

PROJECT_FOLDER = Path(__file__).resolve().parent
DATA_FOLDER = PROJECT_FOLDER / "data"


def load_json(filename):
    file_path = DATA_FOLDER / filename

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    print("Creating database tables...")
    create_tables()

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    db = SessionLocal()

    try:
        print("Clearing previous restaurant and dish data...")

        db.query(Dish).delete()
        db.query(Restaurant).delete()
        db.commit()

        print("Importing restaurants...")

        for item in restaurants:
            db.add(Restaurant(**item))

        db.commit()

        print("Restaurants imported:", db.query(Restaurant).count())

        print("Importing dishes in batches of 100...")

        batch_size = 100

        for start in range(0, len(dishes), batch_size):
            batch = dishes[start:start + batch_size]

            db.add_all([Dish(**item) for item in batch])
            db.commit()

            completed = min(start + len(batch), len(dishes))
            print(f"Dishes imported: {completed}/{len(dishes)}")

        print("\nDataset imported successfully!")
        print("Total restaurants:", db.query(Restaurant).count())
        print("Total dishes:", db.query(Dish).count())

    except Exception:
        db.rollback()
        print("Import stopped. You can safely retry the import.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
