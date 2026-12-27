import json
import time
import argparse
import urllib.request
import urllib.error
from pathlib import Path
from collections import Counter
from evaluation_metrics import evaluate_intent, summarize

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
            result["semantic_checks"] = evaluate_intent(intent, response)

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
        "semantic_check_counts": summarize(r.get("semantic_checks", {}) for r in results),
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

def offline_report():
    intents = json.loads(INTENTS_FILE.read_text(encoding="utf-8"))
    saved = json.loads((OUTPUT_DIR / "evaluation_results.json").read_text(encoding="utf-8"))
    by_id = {r.get("id"): r for r in saved.get("results", [])}
    results = []
    for intent in intents:
        record = by_id.get(intent.get("id"), {})
        checks = evaluate_intent(intent, record)
        results.append({"id": intent.get("id"), "http_status": record.get("status", "MISSING"),
                        "semantic_checks": checks})
    return {"total_intents": len(results),
            "http_status_counts": dict(Counter(r["http_status"] for r in results)),
            "semantic_check_counts": summarize(r["semantic_checks"] for r in results),
            "note": "Historical results lack structured recommendations and tool events. Unknown checks require fresh evidence.",
            "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Twiggy responses.")
    parser.add_argument("--live", action="store_true",
                        help="Call the local API, create evaluation users and overwrite saved results.")
    args = parser.parse_args()
    if args.live:
        main()
    else:
        print(json.dumps(offline_report(), indent=2, ensure_ascii=False))
