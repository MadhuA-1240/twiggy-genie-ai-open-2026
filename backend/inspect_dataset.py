
import json
from pathlib import Path

DATA_FOLDER = Path(__file__).parent.parent

for filename in ["restaurants.json", "dishes.json", "intents.json"]:
    filepath = DATA_FOLDER / filename

    with open(filepath, "r", encoding="utf-8") as file:
        data = json.load(file)

    print(f"\n--- {filename} ---")

    if isinstance(data, list):
        print("Total records:", len(data))
        if data:
            print("First record:", json.dumps(data[0], indent=2))
    elif isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))
        print("Sample:", json.dumps(data, indent=2)[:1500])
    else:
        print("Data type:", type(data).__name__)
