import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from cart_switch import RestrictionSession, replace_cart
from food_filters import (
    context_allows, conversation_restrictions, filter_menu_dishes,
    merge_contexts, preview_context, resolve_clarification,
)


def user(text):
    return {"role": "user", "content": text}


def dish(name, allergens, verified=True, veg="veg", jain=True):
    return SimpleNamespace(name=name, allergens=allergens, allergen_info_verified=verified,
                           veg_type=veg, jain_friendly=jain)


class RestrictionTests(unittest.TestCase):
    def test_common_expressions(self):
        for text in ("peanut-free and dairy-free", "no peanuts or dairy",
                     "allergic to peanuts and dairy", "peanut allergy and dairy allergy"):
            with self.subTest(text=text):
                context = conversation_restrictions([user(text)])
                self.assertEqual(context["exclude_allergens"], ["dairy", "peanut"])
                self.assertFalse(context.get("unresolved"))

    def test_ambiguous_and_unsupported_block_until_clarified(self):
        context = conversation_restrictions([user("allergic to nuts and sulfites")])
        self.assertEqual(context["unresolved"], ["nuts", "sulfites"])
        self.assertFalse(context_allows(dish("Rice", ["milk"]), context))
        with self.assertRaises(ValueError):
            preview_context(context, complete=True, confirmed=True)
        clarified = resolve_clarification(context, "clarify nuts as tree nut")
        self.assertEqual(clarified["unresolved"], ["sulfites"])
        self.assertEqual(clarified["exclude_allergens"], ["tree_nut"])
        self.assertEqual(resolve_clarification(clarified, "clarify sulfites as unknown"), clarified)
        supplied = merge_contexts({"exclude_allergens": ["nuts"]})
        self.assertEqual(supplied["unresolved"], ["nuts"])
        self.assertFalse(context_allows(dish("Rice", ["soy"]), supplied))

    def test_clarification_survives_history(self):
        context = conversation_restrictions([
            user("no nuts"), user("clarify nuts as peanut"), user("show lunch")
        ])
        self.assertEqual(context["exclude_allergens"], ["peanut"])
        self.assertFalse(context.get("unresolved"))

    def test_menu_applies_profile_and_conversation(self):
        dishes = [dish("allowed", ["soy"]), dish("peanut", ["peanut"]),
                  dish("unknown", ["soy"], False), dish("egg", ["soy"], veg="egg"),
                  dish("profile blocked", ["milk"])]
        profile = Mock(side_effect=lambda d: d.name != "profile blocked")
        context = {"diets": ["jain"], "exclude_allergens": ["peanut", "dairy"]}
        result = filter_menu_dishes(dishes, profile, context)
        self.assertEqual([d.name for d in result], ["allowed"])
        self.assertEqual(profile.call_count, len(dishes))
        with self.assertRaises(ValueError):
            filter_menu_dishes(dishes, profile, {"unresolved": ["nuts"]})

    def test_invalid_replacement_preserves_cart(self):
        previous = SimpleNamespace(status="ACTIVE", items=["original"])
        db, make_cart, make_item = Mock(), Mock(), Mock()
        def validate():
            if not context_allows(dish("bad", ["peanut"]), {"exclude_allergens": ["peanut"]}):
                raise ValueError("Rejected")
        with self.assertRaises(ValueError):
            replace_cart(db, previous, validate, make_cart, make_item)
        self.assertEqual(previous.status, "ACTIVE")
        self.assertEqual(previous.items, ["original"])
        db.add.assert_not_called()
        db.commit.assert_not_called()
        make_cart.assert_not_called()
        make_item.assert_not_called()

    def test_valid_replacement_commits_once(self):
        previous = SimpleNamespace(status="ACTIVE")
        db = Mock()
        new = SimpleNamespace(id="new")
        item = object()
        result = replace_cart(db, previous, lambda: None, lambda: new, lambda c: item)
        self.assertIs(result, new)
        self.assertEqual(previous.status, "SUPERSEDED")
        self.assertEqual(db.add.call_count, 2)
        db.commit.assert_called_once()

    def test_failed_commit_rolls_back(self):
        db = Mock()
        db.commit.side_effect = RuntimeError("failed")
        with self.assertRaises(RuntimeError):
            replace_cart(db, SimpleNamespace(status="ACTIVE"), lambda: None,
                         lambda: object(), lambda c: object())
        db.rollback.assert_called_once()


class RequestFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_menu_and_cart_receive_context(self):
        upstream = SimpleNamespace(call_tool=AsyncMock(return_value={"ok": True}))
        context = merge_contexts({"diets": ["veg"], "exclude_allergens": ["peanut"]})
        session = RestrictionSession(upstream, context)
        await session.call_tool("get_menu", {"restaurant_id": "R1"})
        upstream.call_tool.assert_awaited_with("get_menu", {
            "restaurant_id": "R1", "restriction_context": context})
        await session.call_tool("add_to_cart", {"dish_id": "D1", "replace_existing": True})
        upstream.call_tool.assert_awaited_with("add_to_cart", {
            "dish_id": "D1", "restriction_context": context})
        await session.replace_confirmed_cart("D2", 2)
        upstream.call_tool.assert_awaited_with("add_to_cart", {
            "dish_id": "D2", "quantity": 2, "restriction_context": context,
            "replace_existing": True})


if __name__ == "__main__":
    unittest.main()
