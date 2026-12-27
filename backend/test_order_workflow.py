"""Exercise application routes using an in-memory Python fake, without a database."""

import importlib.util
import itertools
import json
import sys
import types
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

try:
    from fastapi.testclient import TestClient
    import google.oauth2.id_token
except ImportError as exc:
    raise unittest.SkipTest("Backend dependencies are required for route tests") from exc

from order_workflow import order_fingerprint, snapshot_matches

ROOT = Path(__file__).resolve().parent


class Column:
    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, owner):
        return self if obj is None else obj.__dict__.get(self.name)

    def __set__(self, obj, value):
        obj.__dict__[self.name] = value

    def __eq__(self, value):
        return lambda row: getattr(row, self.name) == value

    def __ge__(self, value):
        return lambda row: (getattr(row, self.name) or 0) >= value

    def ilike(self, value):
        needle = value.strip("%").casefold()
        return lambda row: needle in str(getattr(row, self.name) or "").casefold()

    def desc(self):
        return self


class Record:
    def __init__(self, **values):
        for key, value in values.items():
            setattr(self, key, value)


def model(name, fields):
    return type(name, (Record,), {field: Column() for field in fields.split()})


Restaurant = model("Restaurant", "id name city cuisine description lat lng rating open_hours is_open price_band")
Dish = model("Dish", "id restaurant_id name veg_type jain_friendly spice_level allergens allergen_info_verified price prep_minutes rating")
User = model("User", "id name email city diet allergens default_budget address token password_hash")
Cart = model("Cart", "id user_id status")
CartItem = model("CartItem", "id cart_id dish_id quantity")
OrderConfirmation = model("OrderConfirmation", "id user_id cart_id confirmation_id total expires_at status")
Order = model("Order", "id user_id restaurant_id status total delivery_address created_at")
OrderItem = model("OrderItem", "id order_id dish_id dish_name price quantity")
MODELS = (Restaurant, Dish, User, Cart, CartItem, OrderConfirmation, Order, OrderItem)


class Query:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter(self, *conditions):
        self.rows = [row for row in self.rows if all(c(row) for c in conditions)]
        return self

    def order_by(self, column):
        self.rows.sort(key=lambda row: getattr(row, column.name) or 0, reverse=True)
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return list(self.rows)


class FakeSession:
    def __init__(self):
        self.rows = {cls: [] for cls in MODELS}
        self.commits = 0

    def query(self, cls):
        return Query(self.rows[cls])

    def add(self, row):
        self.rows[type(row)].append(row)

    def delete(self, row):
        self.rows[type(row)].remove(row)

    def commit(self):
        self.commits += 1

    def flush(self):
        pass

    def refresh(self, row):
        pass

    def rollback(self):
        raise AssertionError("Unexpected rollback in fake session")


def load_app():
    database = types.ModuleType("database")
    for cls in MODELS:
        setattr(database, cls.__name__, cls)
    database.SessionLocal = Mock(side_effect=AssertionError("Database access forbidden"))
    database.create_tables = Mock()
    auth = types.ModuleType("auth_utils")
    auth.hash_password = lambda password: "test:" + password
    auth.verify_password = lambda password, stored: stored == "test:" + password
    auth.create_token = lambda: uuid.uuid4().hex
    auth.create_user_id = lambda: uuid.uuid4().hex
    chat = types.ModuleType("chat")
    chat.run_genie_chat = AsyncMock(return_value={"reply": "mocked"})
    spec = importlib.util.spec_from_file_location("twiggy_test_app", ROOT / "main.py")
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"database": database, "auth_utils": auth, "chat": chat}), \
         patch("dotenv.load_dotenv", return_value=False):
        spec.loader.exec_module(module)
    database.create_tables.assert_called_once()
    return module


class OrderingFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_app()

    def setUp(self):
        self.db = FakeSession()
        self.user = User(id="U1", city="Pune", diet="veg", allergens=[], default_budget=500, address="Test")
        self.db.add(self.user)
        self.db.add(User(id="U2", city="Pune", diet="veg", allergens=[]))
        for rid, name in (("R1", "First"), ("R2", "Second")):
            self.db.add(Restaurant(id=rid, name=name, city="Pune", cuisine="Indian", rating=4.5, is_open=True))
        for did, rid, name, price, kind, allergens, verified in (
            ("D1", "R1", "Paneer Biryani", 200, "veg", ["milk"], True),
            ("D2", "R1", "Veg Biryani", 200, "veg", ["soy"], True),
            ("D3", "R2", "Chicken Biryani", 180, "nonveg", ["soy"], True),
            ("D4", "R2", "Jain Biryani", 210, "veg", ["peanut"], False),
            ("D5", "R2", "Veg Pizza", 180, "veg", ["soy"], True),
        ):
            self.db.add(Dish(id=did, restaurant_id=rid, name=name, price=price, veg_type=kind,
                             jain_friendly=kind == "veg", allergens=allergens,
                             allergen_info_verified=verified, rating=4, prep_minutes=15))
        self.module.app.dependency_overrides[self.module.get_db] = lambda: self.db
        self.module.app.dependency_overrides[self.module.get_current_user] = lambda: self.user
        self.client = TestClient(self.module.app)

    def tearDown(self):
        self.client.close()
        self.module.app.dependency_overrides.clear()

    def add(self, dish_id, quantity=1, **extra):
        return self.client.post("/api/cart/items", json={"dish_id": dish_id, "quantity": quantity, **extra})

    def preview(self, **extra):
        return self.client.post("/api/orders/preview", json={
            "restriction_context": {}, "context_complete": True, **extra})

    def test_search_and_menu_restrictions(self):
        result = self.client.get("/api/restaurants/search", params={
            "city": "Pune", "dish_name": "biryani", "exclude_allergens": "dairy"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual([d["id"] for r in result.json()["restaurants"] for d in r["matching_dishes"]], ["D2"])
        menu = self.client.get("/api/restaurants/R1/menu", params={
            "restriction_context": json.dumps({"exclude_allergens": ["dairy"]})})
        self.assertEqual([d["id"] for d in menu.json()["menu"]], ["D2"])

    def test_search_eta_filters_each_dish_and_requires_location(self):
        first = self.db.rows[Restaurant][0]
        first.lat, first.lng = 18.5, 73.8
        self.db.rows[Dish][1].prep_minutes = 60
        params = {"city": "Pune", "max_eta": 30, "customer_lat": 18.5, "customer_lng": 73.8}
        result = self.client.get("/api/restaurants/search", params=params)
        self.assertEqual(result.status_code, 200)
        self.assertEqual([d["id"] for r in result.json()["restaurants"] for d in r["matching_dishes"]],
                         ["D1"])
        without_location = self.client.get("/api/restaurants/search", params={"city": "Pune", "max_eta": 30})
        self.assertEqual(without_location.status_code, 200)
        self.assertEqual(without_location.json()["restaurants"], [])

    def test_city_discovery_without_verified_peanut_data(self):
        self.user.allergens = ["peanut"]
        self.db.rows[Restaurant][0].city = "Hyderabad"
        self.db.rows[Restaurant][1].city = "Bengaluru"
        for dish in self.db.rows[Dish]:
            dish.allergen_info_verified = False
        for city, restaurant_id in (("Hyderabad", "R1"), ("Bengaluru", "R2")):
            with self.subTest(city=city):
                response = self.client.get("/api/restaurants/search", params={
                    "city": city, "requested_diet": "veg", "max_price": 2000}).json()
                self.assertEqual(response["restaurants"], [])
                self.assertEqual([r["id"] for r in response["discovery_restaurants"]], [restaurant_id])
                restaurant = response["discovery_restaurants"][0]
                self.assertTrue(restaurant["allergen_verification_pending"])
                self.assertEqual(restaurant["matching_dishes"], [])
        self.assertEqual(self.add("D1").status_code, 403)
        self.assertEqual(self.preview().status_code, 404)

    def test_discovery_only_returns_verified_compatible_dishes(self):
        self.user.allergens = ["peanut"]
        first, second = self.db.rows[Dish][:2]
        first.allergens = ["peanut"]
        second.allergens = ["soy"]
        result = self.client.get("/api/restaurants/search", params={
            "city": "Pune", "requested_diet": "veg"}).json()
        dishes = [d for r in result["restaurants"] for d in r["matching_dishes"]]
        self.assertIn("D2", [d["id"] for d in dishes])
        self.assertNotIn("D1", [d["id"] for d in dishes])
        self.assertTrue(all(d["allergen_info_verified"] for d in dishes))
        self.assertEqual(self.add("D2").status_code, 200)
        preview = self.preview().json()
        second.allergen_info_verified = False
        self.assertEqual(self.preview().status_code, 403)
        self.assertEqual(self.client.post("/api/orders/place", json={
            "confirmation_id": preview["confirmation_id"], "restriction_context": {},
            "confirm_order": True}).status_code, 403)
        self.assertEqual(self.db.rows[Order], [])

    def test_signup_login_and_preferences_keep_account(self):
        signup = self.client.post("/api/auth/signup", json={
            "name": "Test User", "email": "test@example.invalid", "password": "test-password",
            "city": "Pune", "diet": "veg", "allergens": [], "default_budget": 500})
        self.assertEqual(signup.status_code, 200)
        login = self.client.post("/api/auth/login", json={
            "email": "test@example.invalid", "password": "test-password"})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.post("/api/auth/login", json={
            "email": "test@example.invalid", "password": "wrong"}).status_code, 401)
        original_id = self.user.id
        user_count = len(self.db.rows[User])
        response = self.client.patch("/api/auth/preferences", json={
            "city": "Mumbai", "diet": "jain", "allergens": ["peanuts"], "default_budget": 350})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], original_id)
        self.assertEqual(response.json()["allergens"], ["peanut"])
        self.assertEqual(self.client.get("/api/auth/me").json()["city"], "Mumbai")
        self.assertEqual(len(self.db.rows[User]), user_count)

    def test_cart_remove_and_invalid_switch_preserves_original(self):
        self.assertEqual(self.add("D1", 2).status_code, 200)
        before = self.client.get("/api/cart").json()
        self.assertEqual(self.add("D3", replace_existing=True).status_code, 403)
        self.assertEqual(self.add("D4", replace_existing=True,
                                  restriction_context={"exclude_allergens": ["peanut"]}).status_code, 403)
        self.assertEqual(self.client.get("/api/cart").json(), before)
        self.assertEqual(self.add("D5", replace_existing=True).status_code, 200)
        self.assertEqual(self.client.get("/api/cart").json()["items"][0]["dish_id"], "D5")
        self.assertEqual(self.client.delete("/api/cart/items/D5").status_code, 200)
        self.assertEqual(self.client.get("/api/cart").json()["total"], 0)

    def test_preview_confirmation_and_same_total_change(self):
        self.assertEqual(self.add("D1", 2).status_code, 200)
        self.assertEqual(self.client.post("/api/orders/preview").status_code, 409)
        preview = self.preview().json()
        self.assertEqual(preview["total"], 400)
        self.assertEqual(preview["items"][0]["quantity"], 2)
        self.assertEqual(preview["items"][0]["price"], 200)
        self.client.delete("/api/cart/items/D1")
        self.add("D2", 2)
        place = self.client.post("/api/orders/place", json={
            "confirmation_id": preview["confirmation_id"], "restriction_context": {}, "confirm_order": True})
        self.assertEqual(place.status_code, 409)
        self.assertEqual(self.db.rows[Order], [])

    def test_place_track_cancel_and_repeat(self):
        self.add("D2", 2)
        preview = self.preview().json()
        payload = {"confirmation_id": preview["confirmation_id"], "restriction_context": {}, "confirm_order": True}
        self.assertEqual(self.client.post("/api/orders/place", json={
            **payload, "confirm_order": False}).status_code, 400)
        self.assertEqual(self.db.rows[Order], [])
        placed = self.client.post("/api/orders/place", json=payload)
        self.assertEqual(placed.status_code, 200)
        order_id = placed.json()["order_id"]
        self.assertNotEqual(self.client.post("/api/orders/place", json=payload).status_code, 200)
        tracked = self.client.get("/api/orders/" + order_id).json()
        self.assertEqual(tracked["total"], 400)
        self.assertEqual(tracked["items"][0]["dish_id"], "D2")
        self.assertEqual(self.client.post("/api/orders/" + order_id + "/cancel").json()["status"], "CANCELLED")
        self.assertEqual(self.client.post("/api/orders/" + order_id + "/cancel").status_code, 400)
        self.user = User(id="U2")
        self.module.app.dependency_overrides[self.module.get_current_user] = lambda: self.user
        self.assertEqual(self.client.get("/api/orders/" + order_id).status_code, 404)

    def test_context_and_missing_confirmation(self):
        context = {"exclude_allergens": ["dairy"]}
        self.assertEqual(self.add("D1", restriction_context=context).status_code, 403)
        self.assertEqual(self.add("D2", restriction_context=context).status_code, 200)
        preview = self.preview(restriction_context=context).json()
        self.assertEqual(self.client.post("/api/orders/place", json={
            "confirmation_id": preview["confirmation_id"], "restriction_context": {},
            "confirm_order": True}).status_code, 409)
        self.assertEqual(self.db.rows[Order], [])

    def test_multi_item_preview_and_extra_confirmation(self):
        self.add("D1", 10)
        self.add("D2", 2)
        preview = self.preview().json()
        self.assertEqual(preview["total"], 2400)
        self.assertTrue(preview["requires_extra_confirmation"])
        self.assertEqual({i["dish_id"]: (i["quantity"], i["price"], i["item_total"])
                          for i in preview["items"]},
                         {"D1": (10, 200, 2000), "D2": (2, 200, 400)})
        request = {"confirmation_id": preview["confirmation_id"],
                   "restriction_context": {}, "confirm_order": True}
        self.assertEqual(self.client.post("/api/orders/place", json=request).status_code, 400)
        self.assertEqual(self.db.rows[Order], [])
        self.assertEqual(self.client.post("/api/orders/place", json={
            **request, "confirm_over_budget": True}).status_code, 200)

    def test_expired_preview_and_closed_restaurant(self):
        self.add("D1")
        preview = self.preview().json()
        self.db.rows[OrderConfirmation][0].expires_at = datetime.utcnow() - timedelta(minutes=1)
        request = {"confirmation_id": preview["confirmation_id"],
                   "restriction_context": {}, "confirm_order": True}
        self.assertEqual(self.client.post("/api/orders/place", json=request).status_code, 400)
        self.db.rows[Restaurant][0].is_open = False
        self.assertEqual(self.preview().status_code, 400)
        self.assertEqual(self.db.rows[Order], [])

    def test_mcp_tools_against_mocked_application(self):
        try:
            import mcp  # noqa: F401
        except ImportError:
            self.skipTest("MCP dependency is unavailable")
        spec = importlib.util.spec_from_file_location("twiggy_test_tools", ROOT / "mcp_server" / "server.py")
        tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tools)

        def local_request(method, path, **kwargs):
            if "json" in kwargs and isinstance(kwargs["json"], dict):
                kwargs["json"] = {k: v for k, v in kwargs["json"].items() if v is not None}
            response = self.client.request(method, path, **kwargs)
            if response.is_error:
                raise RuntimeError(f"Backend returned HTTP {response.status_code}")
            return response.json()

        with patch.object(tools, "api_request", side_effect=local_request):
            self.assertTrue(tools.search_restaurants("Pune", dish_name="biryani")["restaurants"])
            self.assertTrue(tools.get_menu("R1", {"exclude_allergens": ["dairy"]})["menu"])
            self.assertTrue(tools.add_to_cart("D2")["success"])
            self.assertEqual(tools.view_cart()["item_count"], 1)
            self.assertEqual(tools.clear_cart()["removed_count"], 1)
            tools.add_to_cart("D2", 2)
            preview = tools.preview_order({}, context_complete=True)
            placed = tools.place_order(preview["confirmation_id"], restriction_context={}, confirm_order=True)
            self.assertEqual(tools.track_order(placed["order_id"])["total"], 400)
            self.assertEqual(tools.cancel_order(placed["order_id"])["status"], "CANCELLED")
            self.assertFalse(tools.add_to_cart("missing")["success"])


class SnapshotTests(unittest.TestCase):
    def test_snapshot_order_independent_and_quantity_sensitive(self):
        rows = [{"dish_id": "A", "dish_name": "A", "price": 100, "quantity": 1},
                {"dish_id": "B", "dish_name": "B", "price": 100, "quantity": 1}]
        context = {"diets": ["veg"]}
        confirmation = "id." + order_fingerprint(rows, "R", context)
        self.assertTrue(snapshot_matches(confirmation, list(reversed(rows)), "R", context))
        self.assertFalse(snapshot_matches(confirmation, [{**rows[0], "quantity": 2}], "R", context))
        self.assertFalse(snapshot_matches(confirmation, rows, "other", context))
        self.assertFalse(snapshot_matches(confirmation, rows, "R", {}))


if __name__ == "__main__":
    unittest.main()
