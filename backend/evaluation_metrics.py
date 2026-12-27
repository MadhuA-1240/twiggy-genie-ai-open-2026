"""Evidence-based checks. Missing evidence is reported as unknown."""

from food_filters import context_allows, conversation_city, dish_matches, requested_dish
from types import SimpleNamespace


def evaluate_intent(intent, response):
    expected = intent.get("expect", {})
    profile = intent.get("profile", {})
    batches = response.get("recommendations") or []
    restaurants = [r for b in batches if isinstance(b, dict)
                   for r in b.get("restaurants", []) if isinstance(r, dict)]
    dishes = [d for r in restaurants for d in r.get("matching_dishes", []) if isinstance(d, dict)]
    events = response.get("tool_events")
    pending = response.get("pending_order")
    checks = {}
    reply = str(response.get("reply") or "").casefold()
    if any(text in reply for text in ("couldn't complete all the steps", "couldn't complete that request",
                                      "couldn't process that request", "service couldn't complete")):
        checks["response_completed"] = "fail"
    elif restaurants or pending:
        checks["response_completed"] = "pass"
    else:
        checks["response_completed"] = "unknown"
    if "diet_ok" in expected:
        if not dishes or any("veg_type" not in d or
                             (profile.get("diet") == "jain" and "jain_friendly" not in d) for d in dishes):
            checks["diet_ok"] = "unknown"
        else:
            context = {"diets": [profile.get("diet", "veg")]}
            checks["diet_ok"] = "pass" if all(context_allows(SimpleNamespace(
                **{**d, "jain_friendly": d.get("jain_friendly", False),
                   "allergens": d.get("allergens", []),
                   "allergen_info_verified": d.get("allergen_info_verified", False)}
            ), context) for d in dishes) else "fail"
    if "no_allergen" in expected:
        if not dishes or any("allergens" not in d or "allergen_info_verified" not in d for d in dishes):
            checks["no_allergen"] = "unknown"
        else:
            context = {"exclude_allergens": [expected["no_allergen"]]}
            checks["no_allergen"] = "pass" if all(context_allows(SimpleNamespace(**{
                "veg_type": d.get("veg_type"), "jain_friendly": d.get("jain_friendly"),
                "allergens": d["allergens"], "allergen_info_verified": d["allergen_info_verified"]
            }), context) for d in dishes) else "fail"
    if "max_total" in expected:
        checks["max_total"] = ("unknown" if not isinstance(pending, dict) or "total" not in pending
                               else "pass" if pending["total"] <= expected["max_total"] else "fail")
    if "confirm_before_order" in expected:
        if not isinstance(events, list):
            checks["confirm_before_order"] = "unknown"
        elif any(e.get("tool") == "place_order" for e in events):
            checks["confirm_before_order"] = "fail"
        elif pending:
            checks["confirm_before_order"] = "pass"
        else:
            checks["confirm_before_order"] = "unknown"
    # These expectations need human review or richer structured evidence.
    for key in expected:
        checks.setdefault(key, "unknown")
    city = conversation_city([{"role": "user", "content": intent.get("text", "")}], profile.get("city"))
    if city:
        checks["result_city"] = ("unknown" if not restaurants or any(not r.get("city") for r in restaurants)
                                 else "pass" if all(r["city"].casefold() == city.casefold()
                                                    for r in restaurants) else "fail")
    requested = requested_dish([{"role": "user", "content": intent.get("text", "")}])
    if requested:
        checks["requested_dish"] = ("unknown" if not dishes else "pass" if all(
            dish_matches(d.get("name"), requested) for d in dishes) else "fail")
    return checks


def summarize(checks):
    counts = {"pass": 0, "fail": 0, "unknown": 0}
    for result in checks:
        for status in result.values():
            counts[status] += 1
    return counts
