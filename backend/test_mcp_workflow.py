"""Mocked chat and MCP integration checks. No services or credentials are used."""

import importlib.util
import json
import os
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

try:
    import google.genai
    import mcp
except ImportError as exc:
    raise unittest.SkipTest("Backend dependencies are required for MCP tests") from exc

ROOT = Path(__file__).resolve().parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_chat():
    getenv = os.getenv
    def test_getenv(key, default=None):
        return "test-placeholder" if key == "GEMINI_API_KEY" else getenv(key, default)
    with patch("os.getenv", side_effect=test_getenv), \
         patch("dotenv.load_dotenv", return_value=False), \
         patch("google.genai.Client", return_value=Mock()):
        return load_module("twiggy_test_chat", ROOT / "chat.py")


def tool_result(payload, error=False):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=json.dumps(payload))],
                           isError=error)


class ChatWorkflowTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.chat = load_chat()

    async def run_chat(self, messages, results, context=None, tool_name="search_restaurants", profile_city="Pune"):
        upstream = SimpleNamespace(initialize=AsyncMock(),
                                   list_tools=AsyncMock(return_value=SimpleNamespace(tools=[])),
                                   call_tool=AsyncMock(side_effect=results))
        @asynccontextmanager
        async def transport(*args, **kwargs):
            yield None, None, None
        @asynccontextmanager
        async def client(*args):
            yield upstream
        response = SimpleNamespace(
            function_calls=[SimpleNamespace(name=tool_name, args={"city": "Delhi"})],
            candidates=[SimpleNamespace(content=SimpleNamespace(parts=[]))],
        )
        with patch.object(self.chat, "streamablehttp_client", transport), \
             patch.object(self.chat, "ClientSession", client), \
             patch.object(self.chat, "generate_gemini_response", AsyncMock(return_value=response)) as gemini:
            result = await self.chat.run_genie_chat("test-token", messages, profile_city, context)
        return result, upstream, gemini

    async def test_natural_language_search_uses_city_dish_and_restrictions(self):
        data = {"restaurants": [{"id": "R1", "name": "First", "city": "Mumbai",
                                  "matching_dishes": [{"id": "D1", "name": "Paneer Biryani",
                                                       "price": 200, "veg_type": "veg"}]}]}
        context = {"diets": ["veg"], "exclude_allergens": ["peanut"]}
        result, upstream, gemini = await self.run_chat(
            [{"role": "user", "content": "Find biryani in Mumbai, only vegetarian"}],
            [tool_result(data)], context)
        name, args = upstream.call_tool.await_args.args
        self.assertEqual(name, "search_restaurants")
        self.assertEqual(args["city"], "Mumbai")
        self.assertEqual(args["dish_name"], "biryani")
        self.assertEqual(args["exclude_allergens"], ["peanut"])
        self.assertEqual(args["requested_diet"], "veg")
        self.assertEqual(len(result["recommendations"][0]["restaurants"]), 1)
        gemini.assert_awaited_once()

    async def test_search_failure_returns_no_invented_recommendations(self):
        result, _, _ = await self.run_chat(
            [{"role": "user", "content": "Find pizza"}], [tool_result({"error": "unavailable"}, True)])
        self.assertEqual(result["recommendations"], [])
        self.assertIn("couldn't complete", result["reply"])

    async def test_city_discovery_labels_unverified_without_recommending_dishes(self):
        for city in ("Hyderabad", "Bengaluru"):
            with self.subTest(city=city):
                pending = {"id": "R1", "name": "Example", "city": city,
                           "matching_dishes": [], "allergen_verification_pending": True}
                result, upstream, _ = await self.run_chat(
                    [{"role": "user", "content": f"Find vegetarian restaurants in {city}."}],
                    [tool_result({"restaurants": [], "discovery_restaurants": [pending]})],
                    {"diets": ["veg"], "exclude_allergens": ["peanut"]})
                name, args = upstream.call_tool.await_args.args
                self.assertEqual((name, args["city"]), ("search_restaurants", city))
                self.assertEqual(result["recommendations"][0]["restaurants"][0]["matching_dishes"], [])
                self.assertIn("cannot recommend", result["reply"])
                self.assertNotIn("peanut-safe", result["reply"])

    async def test_explicit_city_overrides_history_and_new_chat_uses_profile(self):
        for messages, expected in (
            ([{"role": "user", "content": "Find restaurants in Bengaluru"},
              {"role": "user", "content": "Find restaurants in Hyderabad"}], "Hyderabad"),
            ([{"role": "user", "content": "Find vegetarian restaurants"}], "Hyderabad"),
        ):
            result, upstream, _ = await self.run_chat(
                messages, [tool_result({"restaurants": []})], profile_city="Hyderabad")
            self.assertEqual(upstream.call_tool.await_args.args[1]["city"], expected)

    async def test_new_restaurant_discovery_does_not_inherit_old_dish(self):
        pending = {"id": "R1", "name": "Example", "city": "Hyderabad",
                   "matching_dishes": [], "allergen_verification_pending": True}
        result, upstream, _ = await self.run_chat(
            [{"role": "user", "content": "Find chicken biryani in Bengaluru"},
             {"role": "user", "content": "Find vegetarian restaurants in Hyderabad"}],
            [tool_result({"restaurants": [], "discovery_restaurants": [pending]})],
            {"diets": ["veg"], "exclude_allergens": ["peanut"]})
        args = upstream.call_tool.await_args.args[1]
        self.assertEqual(args["city"], "Hyderabad")
        self.assertNotIn("dish_name", args)
        self.assertEqual(len(result["recommendations"][0]["restaurants"]), 1)

    async def test_discovery_cannot_call_cart_tools(self):
        result, upstream, _ = await self.run_chat(
            [{"role": "user", "content": "Find vegetarian restaurants in Hyderabad."}],
            [], tool_name="add_to_cart")
        upstream.call_tool.assert_not_awaited()
        self.assertNotIn("couldn't identify the selected dish", result["reply"])

    async def test_menu_request_forwards_restrictions(self):
        restaurant = {"id": "R1", "name": "First", "city": "Pune"}
        menu = {"restaurant": restaurant, "menu": [{"id": "D1", "name": "Rice", "price": 100}]}
        context = {"diets": ["veg"], "exclude_allergens": ["peanut"]}
        result, upstream, gemini = await self.run_chat(
            [{"role": "user", "content": "Show menu of First"}],
            [tool_result({"restaurants": [restaurant]}), tool_result(menu)], context)
        self.assertIn("Rice", result["reply"])
        self.assertEqual(upstream.call_tool.await_args_list[-1].args,
                         ("get_menu", {"restaurant_id": "R1", "restriction_context": context}))
        gemini.assert_not_awaited()


class MCPWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = load_module("twiggy_test_mcp", ROOT / "mcp_server" / "server.py")

    def test_tool_forwarding(self):
        server = self.server
        with patch.object(server, "api_request", return_value={"ok": True}) as request:
            server.search_restaurants("Pune", dish_name="biryani")
            self.assertEqual(request.call_args.kwargs["params"]["dish_name"], "biryani")
            server.get_menu("R1", {"exclude_allergens": ["peanut"]})
            self.assertEqual(json.loads(request.call_args.kwargs["params"]["restriction_context"]),
                             {"exclude_allergens": ["peanut"]})
            server.add_to_cart("D1", 2)
            self.assertEqual(request.call_args.args, ("POST", "/api/cart/items"))
            server.view_cart()
            self.assertEqual(request.call_args.args, ("GET", "/api/cart"))
            server.preview_order({"diets": ["veg"]}, context_complete=True)
            self.assertTrue(request.call_args.kwargs["json"]["context_complete"])
            server.place_order("test-preview", restriction_context={"diets": ["veg"]}, confirm_order=True)
            self.assertEqual(request.call_args.args, ("POST", "/api/orders/place"))
            self.assertTrue(request.call_args.kwargs["json"]["confirm_order"])
            server.track_order("O1")
            self.assertEqual(request.call_args.args, ("GET", "/api/orders/O1"))
            server.cancel_order("O1")
            self.assertEqual(request.call_args.args, ("POST", "/api/orders/O1/cancel"))

    def test_clear_and_errors(self):
        server = self.server
        with patch.object(server, "api_request", side_effect=[
            {"items": [{"dish_id": "D1"}]}, {"removed_count": 1}, {"items": [], "total": 0}
        ]) as request:
            self.assertEqual(server.clear_cart()["removed_count"], 1)
            self.assertEqual(request.call_args_list[1].args, ("DELETE", "/api/cart"))
        with patch.object(server, "api_request", side_effect=RuntimeError("backend unavailable")):
            self.assertFalse(server.add_to_cart("D1")["success"])
            with self.assertRaises(RuntimeError):
                server.track_order("O1")

    def test_backend_error_translation(self):
        server = self.server
        response = Mock(ok=False, status_code=403)
        response.json.return_value = {"detail": "Dish does not meet restrictions"}
        with patch.object(server, "get_auth_headers", return_value={}), \
             patch.object(server.requests, "request", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403.*restrictions"):
                server.api_request("GET", "/api/restaurants/R1/menu")
        with patch.object(server, "get_auth_headers", return_value={}), \
             patch.object(server.requests, "request",
                          side_effect=server.requests.ConnectionError("unavailable")):
            with self.assertRaisesRegex(RuntimeError, "Could not connect"):
                server.api_request("GET", "/api/cart")


if __name__ == "__main__":
    unittest.main()
