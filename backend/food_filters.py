"""Shared, database-independent food and conversation filters."""

import re
import hashlib
import json


CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai")
CITY_ALIASES = {**{city.casefold(): city for city in CITIES},
                "bangalore": "Bengaluru", "bengalore": "Bengaluru",
                "new delhi": "Delhi"}


def city_in_text(text):
    matches = []
    for alias, city in CITY_ALIASES.items():
        for match in re.finditer(r"\b" + re.escape(alias) + r"\b", str(text), re.I):
            matches.append((match.start(), len(alias), city))
    return max(matches)[2] if matches else None


def conversation_city(messages, profile_city=None):
    for message in reversed(messages or []):
        if isinstance(message, dict) and message.get("role") == "user":
            city = city_in_text(message.get("content", ""))
            if city:
                return city
    return CITY_ALIASES.get(str(profile_city or "").strip().casefold(), profile_city)


def food_words(value):
    return re.findall(r"[a-z0-9]+", str(value or "").casefold())


def dish_matches(name, requested):
    """Match whole words in order, allowing menu size/format suffixes."""
    words, target = food_words(name), food_words(requested)
    if not target:
        return True
    return any(words[i:i + len(target)] == target
               for i in range(len(words) - len(target) + 1))


FOOD_PHRASES = ("chicken biryani", "paneer biryani", "mutton biryani",
                "vegetable biryani", "veg biryani", "egg biryani", "prawn biryani",
                "biryani", "pizza", "prawn curry", "egg fried rice", "fried rice",
                "butter chicken", "paneer butter masala", "dosa", "idli", "burger",
                "noodles", "pasta", "samosa", "thali", "curry")


def requested_dish(messages):
    """Carry the most recent explicit dish through filter-only follow-ups."""
    for message in reversed(messages or []):
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        text = str(message.get("content", ""))
        quoted = re.search(r'\b(?:only|find|want|show|recommend|dish)\s+["\']([^"\']+)["\']', text, re.I)
        if quoted:
            return quoted.group(1).strip()
        for phrase in sorted(FOOD_PHRASES, key=len, reverse=True):
            if re.search(r"\b" + re.escape(phrase) + r"\b", text, re.I):
                return phrase
        # Only inherit a dish for recognizable filter-only follow-ups.
        if not re.search(r"\b(only|just|under|below|budget|city|instead|vegetarian|jain|eggetarian|without|avoid|allergic)\b", text, re.I):
            return None
    return None


def search_limits(text):
    text = str(text or "").casefold()
    limits = {}
    money = r"(?:\u20b9|rs\.?\s*|inr\s*)?"
    for match in re.finditer(r"\b(?:under|below|less than|within|max(?:imum)?(?: budget)?(?: of)?)\s*" +
                             money + r"(\d+(?:\.\d+)?)", text):
        if not re.match(r"\s*(?:min(?:ute)?s?|hours?|hrs?)\b", text[match.end():]):
            limits["max_price"] = float(match.group(1))
            break
    if "max_price" not in limits:
        match = re.search(r"(?:\u20b9|rs\.?\s*|inr\s*)(\d+(?:\.\d+)?)\s*(?:or less|and below|max(?:imum)?)", text)
        if match:
            limits["max_price"] = float(match.group(1))
    duration = re.search(r"\b(\d+)\s*(minutes?|mins?|hours?|hrs?)\b", text)
    if duration:
        limits["max_eta"] = int(duration.group(1)) * (60 if duration.group(2).startswith(("hour", "hr")) else 1)
    return limits


def normalize_allergen(value):
    label = re.sub(r"[\s-]+", "_", str(value or "").strip().casefold())
    return {"peanuts": "peanut", "eggs": "egg", "soya": "soy",
            "tree_nuts": "tree_nut", "treenuts": "tree_nut",
            "treenut": "tree_nut", "dairies": "dairy",
            "shellfishes": "shellfish", "almond": "tree_nut", "almonds": "tree_nut",
            "cashew": "tree_nut", "cashews": "tree_nut",
            "walnut": "tree_nut", "walnuts": "tree_nut"}.get(label, label)


SUPPORTED_ALLERGENS = {"peanut", "milk", "dairy", "gluten", "soy", "egg",
                       "shellfish", "sesame", "tree_nut", "fish", "wheat"}


def diet_allows(veg_type, jain_friendly, diet):
    kind, diet = str(veg_type or "").casefold(), str(diet or "").casefold()
    if diet == "jain":
        return kind == "veg" and jain_friendly is True
    if diet == "veg":
        return kind == "veg"
    if diet == "eggetarian":
        return kind in {"veg", "egg"}
    return diet == "nonveg"


def allergens_allow(labels, verified, exclusions):
    def equivalents(value):
        label = normalize_allergen(value)
        return {"milk", "dairy"} if label in {"milk", "dairy"} else {label}
    required = set().union(*(equivalents(a) for a in exclusions or [])) - {""}
    if not required:
        return True
    if not required <= SUPPORTED_ALLERGENS:
        return False
    if verified is not True or not isinstance(labels, (list, tuple, set)) or not labels:
        return False
    present = set().union(*(equivalents(a) for a in labels))
    return not required.intersection(present)


DIETS = {"veg", "jain", "eggetarian", "nonveg"}


def merge_contexts(*contexts):
    """None means the caller has not supplied conversational context."""
    if all(context is None for context in contexts):
        return None
    diets, allergens, unresolved = set(), set(), set()
    for context in contexts:
        if context is None:
            continue
        if not isinstance(context, dict):
            raise ValueError("Restriction context must be an object.")
        for key, target, normalize in (
            ("diets", diets, lambda x: str(x).strip().casefold()),
            ("exclude_allergens", allergens, normalize_allergen),
        ):
            values = context.get(key, [])
            if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
                raise ValueError("Restriction lists must contain text.")
            target.update(normalize(v) for v in values if normalize(v))
        pending = context.get("unresolved", [])
        if not isinstance(pending, list) or any(not isinstance(v, str) for v in pending):
            raise ValueError("Unresolved restrictions must contain text.")
        unresolved.update(v.strip().casefold() for v in pending if v.strip())
    if not diets <= DIETS:
        raise ValueError("Unsupported dietary restriction.")
    unresolved.update(allergens - SUPPORTED_ALLERGENS)
    allergens.intersection_update(SUPPORTED_ALLERGENS)
    result = {"diets": sorted(diets), "exclude_allergens": sorted(allergens)}
    if unresolved:
        result["unresolved"] = sorted(unresolved)
    return result


def context_allows(dish, context):
    context = merge_contexts(context)
    if context is None:
        return True
    if context.get("unresolved"):
        return False
    return (all(diet_allows(dish.veg_type, dish.jain_friendly, diet)
                for diet in context["diets"])
            and allergens_allow(dish.allergens, getattr(dish, "allergen_info_verified", False),
                                context["exclude_allergens"]))


def filter_menu_dishes(dishes, profile_allows, context):
    context = merge_contexts(context)
    if context and context.get("unresolved"):
        raise ValueError("Clarify unresolved restrictions first.")
    return [dish for dish in dishes if profile_allows(dish) and context_allows(dish, context)]


def context_fingerprint(context):
    normalized = merge_contexts(context)
    return hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()[:24]


def confirmation_matches(confirmation_id, context):
    return confirmation_id.rsplit(".", 1)[-1] == context_fingerprint(context)


def preview_context(context, complete=False, confirmed=False):
    context = merge_contexts(context)
    if context and context.get("unresolved"):
        raise ValueError("Clarify unresolved restrictions before ordering.")
    if (not complete or context is None) and not confirmed:
        raise ValueError("Conversation restrictions require confirmation.")
    return context if context is not None else merge_contexts({})


ALLERGEN_NAMES = {
    "peanut": "peanut", "peanuts": "peanut", "milk": "milk", "dairy": "dairy",
    "gluten": "gluten", "soy": "soy", "soya": "soy", "egg": "egg", "eggs": "egg",
    "shellfish": "shellfish", "sesame": "sesame", "tree nut": "tree_nut",
    "tree nuts": "tree_nut", "fish": "fish", "wheat": "wheat",
    "almond": "tree_nut", "almonds": "tree_nut", "cashew": "tree_nut",
    "cashews": "tree_nut", "walnut": "tree_nut", "walnuts": "tree_nut",
}


def resolve_clarification(context, text):
    match = re.fullmatch(r"\s*clarify\s+(.+?)\s+as\s+(.+?)\s*[.!]?\s*", text, re.I)
    if not match or not context:
        return context
    term, label = (part.strip().casefold() for part in match.groups())
    if term not in context.get("unresolved", []) or label not in ALLERGEN_NAMES:
        return context
    result = merge_contexts(context)
    result["unresolved"] = [v for v in result.get("unresolved", []) if v != term]
    result["exclude_allergens"] = sorted(set(result["exclude_allergens"]) | {ALLERGEN_NAMES[label]})
    return merge_contexts(result)


def conversation_restrictions(messages):
    context = merge_contexts({})
    for message in messages or []:
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        text = str(message.get("content", ""))
        if re.match(r"\s*clarify\s+", text, re.I):
            context = resolve_clarification(context, text)
            continue
        diets, allergens, unresolved = set(), set(), set()
        for pattern, diet in ((r"\bjain\b", "jain"), (r"\beggetarian\b", "eggetarian"),
                              (r"\b(vegetarian|veg only|pure veg)\b", "veg")):
            if re.search(pattern, text, re.I):
                diets.add(diet)
        terms = []
        for match in re.finditer(r"\b([a-z]+(?:\s+nuts?)?)[- ]free\b", text, re.I):
            terms.append(match.group(1))
        for match in re.finditer(r"\b([a-z]+(?:\s+nut)?)\s+allerg(?:y|ies)\b", text, re.I):
            terms.append(match.group(1))
        for match in re.finditer(r"\b(?:avoid|without|exclude|excluding|free from|free of|allergic to|allergy to|no|not contain)\s+([^.!?;\n]+)", text, re.I):
            clause = re.split(r"\b(?:under|below|please|in|for|but|because|(?:and\s+)?I\s+(?:am|have)|with)\b|,\s*(?:I'm|I’m|I am)\b", match.group(1), maxsplit=1, flags=re.I)[0]
            terms.extend(re.split(r",|\band\b|\bor\b", clause, flags=re.I))
        for term in terms:
            term = re.sub(r"^(?:(?:any|the|no|avoid|without|exclude)\s+)+", "", term.strip().casefold())
            if not term:
                continue
            if term in ALLERGEN_NAMES:
                allergens.add(ALLERGEN_NAMES[term])
            else:
                unresolved.add(term)
        context = merge_contexts(context, {"diets": sorted(diets), "exclude_allergens": sorted(allergens),
                                           "unresolved": sorted(unresolved)})
    return context
