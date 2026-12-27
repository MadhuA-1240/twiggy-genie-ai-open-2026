def filter_restaurants_for_request(restaurants, arguments):
    """
    Strictly filter restaurant dishes.
    Unknown allergen information is excluded when an allergen
    restriction has been explicitly requested.
    """

    args = arguments or {}

    max_price = args.get("max_price")
    try:
        max_price = float(max_price) if max_price not in (None, "", 0, "0") else None
    except (TypeError, ValueError):
        max_price = None

    veg_only = bool(args.get("veg_only"))

    try:
        min_rating = float(args.get("min_rating") or 0)
    except (TypeError, ValueError):
        min_rating = 0

    excluded_allergens = {
        normalize_allergen(item)
        for item in (args.get("exclude_allergens") or [])
    }

    filtered = []
    seen_restaurants = set()

    for restaurant in restaurants or []:
        if not isinstance(restaurant, dict):
            continue

        rid = restaurant.get("id")
        identity = str(rid or restaurant.get("name") or id(restaurant))

        if identity in seen_restaurants:
            continue

        try:
            rating = float(restaurant.get("rating") or 0)
        except (TypeError, ValueError):
            rating = 0

        if min_rating and rating < min_rating:
            continue

        dishes = restaurant.get("matching_dishes") or []
        qualifying_dishes = []
        seen_dishes = set()

        for dish in dishes:
            if not isinstance(dish, dict):
                continue

            try:
                price = float(dish.get("price"))
            except (TypeError, ValueError):
                continue

            if max_price is not None and price > max_price:
                continue

            if veg_only and not _is_vegetarian_dish(dish):
                continue

            # Strict allergen verification.
            if excluded_allergens:
                allergen_data = dish.get("allergens")

                # Unknown allergen information is not considered safe.
                if allergen_data is None:
                    continue

                if isinstance(allergen_data, str):
                    allergen_data = re.split(r"[,;]", allergen_data)

                if not isinstance(allergen_data, (list, tuple, set)):
                    continue

                normalized_allergens = {
                    normalize_allergen(item)
                    for item in allergen_data
                    if item
                }

                if excluded_allergens.intersection(normalized_allergens):
                    continue

                # Only explicitly verified allergen metadata is accepted.
                if not dish.get("allergen_info_verified", False):
                    continue

            dish_identity = (
                str(dish.get("id") or dish.get("dish_id") or ""),
                normalize_dish_name(dish.get("name", "")),
                price,
            )

            if dish_identity in seen_dishes:
                continue

            seen_dishes.add(dish_identity)
            qualifying_dishes.append(dish)

        must_have_matching_dishes = (
            max_price is not None
            or veg_only
            or bool(excluded_allergens)
        )

        if must_have_matching_dishes and not qualifying_dishes:
            continue

        updated = dict(restaurant)
        updated["matching_dishes"] = qualifying_dishes

        filtered.append(updated)
        seen_restaurants.add(identity)

    return filtered