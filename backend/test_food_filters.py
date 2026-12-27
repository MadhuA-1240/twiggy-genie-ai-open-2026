import unittest
from types import SimpleNamespace

from food_filters import (
    allergens_allow, conversation_city, diet_allows, dish_matches, requested_dish,
    merge_contexts, context_allows, context_fingerprint, confirmation_matches,
    conversation_restrictions, preview_context,
)


def user(text):
    return {"role": "user", "content": text}


class FoodFilterTests(unittest.TestCase):
    def test_dish_variants(self):
        self.assertTrue(dish_matches("Chicken Biryani (Large)", "biryani"))
        self.assertTrue(dish_matches("Chicken Biryani (Large)", "chicken biryani"))
        self.assertFalse(dish_matches("Paneer Biryani", "chicken biryani"))
        self.assertFalse(dish_matches("Biryani Bowl", "rice"))

    def test_follow_up_dish(self):
        self.assertEqual(requested_dish([user("Find chicken biryani"), user("Only vegetarian")]), "chicken biryani")
        self.assertEqual(requested_dish([user("Find biryani"), user("Find pizza")]), "pizza")
        self.assertIsNone(requested_dish([user("Find biryani"), user("Anything else")]))

    def test_city_precedence(self):
        messages = [user("Find food in Mumbai"), {"role": "assistant", "content": "Pune options"}, user("Only veg")]
        self.assertEqual(conversation_city(messages, "Delhi"), "Mumbai")
        self.assertEqual(conversation_city(messages + [user("Now in Bangalore")], "Delhi"), "Bengaluru")
        self.assertEqual(conversation_city([], "Pune"), "Pune")

    def test_diets(self):
        self.assertTrue(diet_allows("veg", True, "jain"))
        self.assertFalse(diet_allows("veg", False, "jain"))
        self.assertFalse(diet_allows("egg", True, "veg"))
        self.assertTrue(diet_allows("egg", False, "eggetarian"))
        self.assertFalse(diet_allows("nonveg", False, "eggetarian"))

    def test_allergens_fail_closed(self):
        self.assertFalse(allergens_allow(["milk"], False, ["peanut"]))
        self.assertFalse(allergens_allow([], True, ["peanut"]))
        self.assertFalse(allergens_allow(["peanuts"], True, ["peanut"]))
        self.assertFalse(allergens_allow(["tree nuts"], True, ["tree_nut"]))
        self.assertTrue(allergens_allow(["milk"], True, ["peanut"]))
        self.assertTrue(allergens_allow([], False, []))

    def test_context_survives_followups_and_combines(self):
        first = conversation_restrictions([user("Jain food, no peanuts")])
        second = conversation_restrictions([user("Avoid soy")])
        merged = merge_contexts(first, second)
        self.assertEqual(merged, {"diets": ["jain"], "exclude_allergens": ["peanut", "soy"]})
        self.assertEqual(merge_contexts(merged, {}), merged)
        with self.assertRaises(ValueError):
            merge_contexts({"diets": ["unknown"]})

    def test_cart_and_order_eligibility(self):
        dish = SimpleNamespace(veg_type="veg", jain_friendly=True,
                               allergens=["milk"], allergen_info_verified=False)
        restrictions = {"diets": ["jain"], "exclude_allergens": ["peanut"]}
        self.assertFalse(context_allows(dish, restrictions))
        dish.allergen_info_verified = True
        self.assertTrue(context_allows(dish, restrictions))
        dish.allergens = ["peanuts"]
        self.assertFalse(context_allows(dish, restrictions))
        dish.allergens = ["milk"]
        dish.jain_friendly = False
        self.assertFalse(context_allows(dish, restrictions))

    def test_missing_context_requires_confirmation(self):
        with self.assertRaises(ValueError):
            preview_context(None)
        with self.assertRaises(ValueError):
            preview_context({"diets": ["veg"]}, complete=False)
        self.assertEqual(preview_context(None, confirmed=True), merge_contexts({}))
        supplied = {"diets": ["veg"]}
        self.assertEqual(preview_context(supplied, confirmed=True), merge_contexts(supplied))
        self.assertEqual(preview_context(supplied, complete=True), merge_contexts(supplied))

    def test_placement_requires_same_context_as_preview(self):
        context = {"diets": ["veg"], "exclude_allergens": ["peanut"]}
        confirmation = "example." + context_fingerprint(context)
        self.assertTrue(confirmation_matches(confirmation, context))
        self.assertFalse(confirmation_matches(confirmation, {}))
        self.assertFalse(confirmation_matches(confirmation, None))
        self.assertFalse(confirmation_matches("legacy-id", context))


if __name__ == "__main__":
    unittest.main()
