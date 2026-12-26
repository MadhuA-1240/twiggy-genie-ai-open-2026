
import json
from pathlib import Path

from database import SessionLocal, Restaurant, Dish, create_tables

# Dataset files are in the main twiggy-genie folder
PROJECT_FOLDER = Path(__file__).resolve().parent.parent

def load_json(filename):
    file_path = PROJECT_FOLDER / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    create_tables()

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    db = SessionLocal()

    try:
        # Avoid duplicate records when running the importer again
        db.query(Dish).delete()
        db.query(Restaurant).delete()

        for item in restaurants:
            db.add(Restaurant(**item))

        for item in dishes:
            db.add(Dish(**item))

        db.commit()

        print("Dataset imported successfully!")
        print("Restaurants imported:", db.query(Restaurant).count())
        print("Dishes imported:", db.query(Dish).count())

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
