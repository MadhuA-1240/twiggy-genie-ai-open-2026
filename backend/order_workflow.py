"""Compare the exact order shown in a preview with the current cart."""

import hashlib
import json
from food_filters import context_fingerprint


def cart_snapshot_fingerprint(items, restaurant_id):
    rows = sorted(
        (str(item["dish_id"]), str(item["dish_name"]), int(item["price"]), int(item["quantity"]))
        for item in items
    )
    payload = json.dumps([str(restaurant_id), rows], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def order_fingerprint(items, restaurant_id, context):
    payload = cart_snapshot_fingerprint(items, restaurant_id) + "." + context_fingerprint(context)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()[:24]


def snapshot_matches(confirmation_id, items, restaurant_id, context):
    parts = confirmation_id.split(".")
    return len(parts) == 2 and parts[1] == order_fingerprint(items, restaurant_id, context)
