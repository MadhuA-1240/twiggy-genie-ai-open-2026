import test from "node:test";
import assert from "node:assert/strict";
import {
  mergeRestaurants, visibleRecommendations, groupToolActivity, isNearChatBottom
} from "./recommendationUtils.js";

test("merges repeated restaurants and dishes without changing input", () => {
  const batches = [
    { restaurants: [{ id: "R1", matching_dishes: [{ id: "D1" }] }] },
    { restaurants: [{ id: "R1", matching_dishes: [{ id: "D1" }, { id: "D2" }] }] }
  ];
  const merged = mergeRestaurants(batches);
  assert.equal(merged.length, 1);
  assert.deepEqual(merged[0].matching_dishes.map(d => d.id), ["D1", "D2"]);
  assert.equal(batches[0].restaurants[0].matching_dishes.length, 1);
});

test("initial results are limited and can be expanded", () => {
  const restaurants = [1, 2, 3, 4];
  assert.deepEqual(visibleRecommendations(restaurants, false), [1, 2, 3]);
  assert.deepEqual(visibleRecommendations(restaurants, true), restaurants);
});

test("groups activity and follows only near the bottom", () => {
  assert.deepEqual(groupToolActivity([
    { tool: "search_restaurants" }, { tool: "search_restaurants", cached: true }
  ]), [{ tool: "search_restaurants", count: 2, cached: 1 }]);
  assert.equal(isNearChatBottom({ scrollHeight: 1000, scrollTop: 850, clientHeight: 100 }), true);
  assert.equal(isNearChatBottom({ scrollHeight: 1000, scrollTop: 200, clientHeight: 100 }), false);
});
