"""Request-scoped search reuse and stable recommendation merging."""

import json
import re

from food_filters import CITY_ALIASES, normalize_allergen


def search_key(arguments):
    args = dict(arguments or {})
    defaults = {"cuisine": "", "veg_only": False, "max_price": 0,
                "min_rating": 0, "max_eta": 0, "dish_name": "",
                "exclude_allergens": [], "requested_diet": ""}
    normalized = {**defaults, **args}
    for key in ("city", "cuisine", "dish_name", "requested_diet"):
        if normalized.get(key) is None:
            normalized[key] = ""
        if isinstance(normalized.get(key), str):
            normalized[key] = " ".join(normalized[key].casefold().split())
    city = normalized.get("city")
    normalized["city"] = CITY_ALIASES.get(city, city)
    for key in ("max_price", "min_rating", "max_eta"):
        if normalized.get(key) is None:
            normalized[key] = 0
        try:
            normalized[key] = float(normalized[key])
        except (TypeError, ValueError):
            pass
    normalized["exclude_allergens"] = sorted({
        normalize_allergen(a) for a in normalized.get("exclude_allergens") or []
    })
    if normalized.get("veg_only") is None:
        normalized["veg_only"] = False
    return json.dumps(normalized, sort_keys=True, ensure_ascii=False)


def finish_after_search(tool_names, message, all_cached=False):
    """Leave action requests to the existing multi-step workflow."""
    action = re.search(r"\b(add|order|place|buy|checkout|preview|cancel|clear|remove)\b",
                       message or "", re.I)
    return (bool(tool_names) and all(name == "search_restaurants" for name in tool_names)
            and (not action or all_cached))


class SearchCacheSession:
    def __init__(self, session, successful):
        self.session = session
        self.successful = successful
        self.cache = {}
        self.last_search_cached = False

    async def call_tool(self, name, arguments):
        self.last_search_cached = False
        if name != "search_restaurants":
            return await self.session.call_tool(name, arguments)
        key = search_key(arguments)
        if key in self.cache:
            self.last_search_cached = True
            return self.cache[key]
        result = await self.session.call_tool(name, arguments)
        if self.successful(result):
            self.cache[key] = result
        return result


def merge_recommendations(batches):
    restaurants = {}
    for batch in batches:
        if not isinstance(batch, dict):
            continue
        for restaurant in batch.get("restaurants") or []:
            if not isinstance(restaurant, dict):
                continue
            identity = str(restaurant.get("id") or (
                str(restaurant.get("name", "")).casefold() + "|" +
                str(restaurant.get("city", "")).casefold()))
            if not identity or identity == "|":
                continue
            if identity not in restaurants:
                restaurants[identity] = {**restaurant, "matching_dishes": []}
            target = restaurants[identity]["matching_dishes"]
            seen = {str(d.get("id") or d.get("dish_id") or
                        (str(d.get("name", "")).casefold(), d.get("price"))) for d in target}
            for dish in restaurant.get("matching_dishes") or []:
                if not isinstance(dish, dict):
                    continue
                key = str(dish.get("id") or dish.get("dish_id") or
                          (str(dish.get("name", "")).casefold(), dish.get("price")))
                if key not in seen:
                    target.append(dish)
                    seen.add(key)
    return [{"restaurants": list(restaurants.values())}] if restaurants else []
