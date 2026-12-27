export function mergeRestaurants(batches) {
  const restaurants = new Map();
  for (const batch of Array.isArray(batches) ? batches : []) {
    for (const restaurant of Array.isArray(batch?.restaurants) ? batch.restaurants : []) {
      if (!restaurant) continue;
      const key = String(restaurant.id || `${restaurant.name || ""}|${restaurant.city || ""}`.toLowerCase());
      if (key === "|") continue;
      if (!restaurants.has(key)) restaurants.set(key, { ...restaurant, matching_dishes: [] });
      const target = restaurants.get(key).matching_dishes;
      const seen = new Set(target.map(dishKey));
      for (const dish of Array.isArray(restaurant.matching_dishes) ? restaurant.matching_dishes : []) {
        if (!dish) continue;
        const id = dishKey(dish);
        if (!seen.has(id)) {
          target.push(dish);
          seen.add(id);
        }
      }
    }
  }
  return [...restaurants.values()];
}

function dishKey(dish) {
  return String(dish.id || dish.dish_id || `${dish.name || ""}|${dish.price ?? ""}`.toLowerCase());
}

export function visibleRecommendations(restaurants, expanded) {
  return expanded ? restaurants : restaurants.slice(0, 3);
}

export function groupToolActivity(events) {
  const groups = new Map();
  for (const event of Array.isArray(events) ? events : []) {
    if (!event?.tool) continue;
    const entry = groups.get(event.tool) || { tool: event.tool, count: 0, cached: 0 };
    entry.count += 1;
    if (event.cached) entry.cached += 1;
    groups.set(event.tool, entry);
  }
  return [...groups.values()];
}

export function isNearChatBottom(element) {
  return element.scrollHeight - element.scrollTop - element.clientHeight < 100;
}
