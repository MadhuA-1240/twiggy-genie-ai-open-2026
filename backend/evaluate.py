import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from collections import Counter

BASE_URL = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent
INTENTS_FILE = ROOT / "intents.json"
OUTPUT_DIR = ROOT / "evaluation"

def post(endpoint, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        BASE_URL + endpoint,
        data=json.dumps(data).encode("utf-8"),
        headers=headers,
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        return json.loads(response.read().decode("utf-8"))

def main():
    intents = json.loads(INTENTS_FILE.read_text(encoding="utf-8"))
    results = []
    tool_counts = Counter()

    print(f"Starting evaluation of {len(intents)} intents...")

    for index, intent in enumerate(intents, 1):
        profile = intent.get("profile", {})
        expected = intent.get("expect", {})

        try:
            token_data = post("/api/eval/token", {
                "diet": profile.get("diet", "veg"),
                "allergens": profile.get("allergens", []),
                "city": profile.get("city", "Hyderabad"),
                "budget": expected.get("max_total", 500)
            })

            started = time.time()
            response = post("/api/chat", {
                "messages": [
                    {"role": "user", "content": intent["text"]}
                ]
            }, token_data["token"])
            latency = round(time.time() - started, 2)

            events = response.get("tool_events", [])
            for event in events:
                tool_counts[event.get("tool", "unknown")] += 1

            result = {
                "id": intent.get("id", index),
                "request": intent["text"],
                "status": "HTTP_SUCCESS",
                "latency_seconds": latency,
                "tools_called": [
                    event.get("tool", "unknown") for event in events
                ],
                "reply": response.get("reply", ""),
                "pending_order": bool(response.get("pending_order"))
            }

        except urllib.error.HTTPError as error:
            result = {
                "id": intent.get("id", index),
                "request": intent.get("text", ""),
                "status": f"HTTP_ERROR_{error.code}",
                "error": error.read().decode("utf-8", errors="replace")
            }
        except Exception as error:
            result = {
                "id": intent.get("id", index),
                "request": intent.get("text", ""),
                "status": "ERROR",
                "error": str(error)
            }

        results.append(result)
        print(f"[{index}/{len(intents)}] {result['status']}")

        time.sleep(0.5)

    successful = sum(
        1 for result in results if result["status"] == "HTTP_SUCCESS"
    )
    latencies = [
        result["latency_seconds"]
        for result in results if "latency_seconds" in result
    ]

    report = {
        "total_intents": len(intents),
        "successful_http_responses": successful,
        "failed_requests": len(intents) - successful,
        "average_latency_seconds": (
            round(sum(latencies) / len(latencies), 2) if latencies else None
        ),
        "tool_call_counts": dict(tool_counts),
        "results": results,
        "note": "HTTP success does not prove semantic task success. Review individual replies and constraint outcomes."
    }

    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "evaluation_results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nEvaluation finished.")
    print(f"Total intents: {len(intents)}")
    print(f"Successful HTTP responses: {successful}")
    print(f"Failed requests: {len(intents) - successful}")
    print(f"Average latency: {report['average_latency_seconds']} seconds")
    print(f"Report saved in: {OUTPUT_DIR}")

if __name__ == "__main__":
    main()
