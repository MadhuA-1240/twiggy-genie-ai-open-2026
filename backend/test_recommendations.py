import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from recommendations import SearchCacheSession, search_key, merge_recommendations, finish_after_search


class RecommendationTests(unittest.TestCase):
    def test_equivalent_searches(self):
        first = {"city": " Bangalore ", "exclude_allergens": ["peanuts", "soy"], "max_price": 300}
        second = {"city": "Bengaluru", "exclude_allergens": ["soy", "peanut"], "max_price": 300.0,
                  "veg_only": False, "cuisine": ""}
        self.assertEqual(search_key(first), search_key(second))
        self.assertNotEqual(search_key(first), search_key({**second, "max_price": 200}))

    def test_merge_dishes_and_restaurants_without_mutating_input(self):
        batches = [{"restaurants": [{"id": "R1", "matching_dishes": [{"id": "D1"}]}]},
                   {"restaurants": [{"id": "R1", "matching_dishes": [{"id": "D1"}, {"id": "D2"}]},
                                    {"id": "R2", "matching_dishes": []}]}]
        merged = merge_recommendations(batches)[0]["restaurants"]
        self.assertEqual([r["id"] for r in merged], ["R1", "R2"])
        self.assertEqual([d["id"] for d in merged[0]["matching_dishes"]], ["D1", "D2"])
        self.assertEqual(len(batches[0]["restaurants"][0]["matching_dishes"]), 1)

    def test_finish_only_for_discovery(self):
        self.assertTrue(finish_after_search(["search_restaurants"], "Find biryani"))
        self.assertFalse(finish_after_search(["search_restaurants"], "Order biryani"))
        self.assertTrue(finish_after_search(["search_restaurants"], "Order biryani", all_cached=True))
        self.assertFalse(finish_after_search(["search_restaurants", "view_cart"], "Find lunch"))
        self.assertFalse(finish_after_search([], "Find lunch"))


class CacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_reuse_is_request_scoped_and_failures_are_not_cached(self):
        upstream = SimpleNamespace(call_tool=AsyncMock(side_effect=["bad", "ok", "other", "new"]))
        cache = SearchCacheSession(upstream, lambda result: result != "bad")
        args = {"city": "Pune"}
        self.assertEqual(await cache.call_tool("search_restaurants", args), "bad")
        self.assertEqual(await cache.call_tool("search_restaurants", args), "ok")
        self.assertEqual(await cache.call_tool("search_restaurants", {"city": "pune"}), "ok")
        self.assertTrue(cache.last_search_cached)
        self.assertEqual(await cache.call_tool("view_cart", {}), "other")
        fresh = SearchCacheSession(upstream, lambda result: True)
        self.assertEqual(await fresh.call_tool("search_restaurants", args), "new")
        self.assertEqual(upstream.call_tool.await_count, 4)


if __name__ == "__main__":
    unittest.main()
