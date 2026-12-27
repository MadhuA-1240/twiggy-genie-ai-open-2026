import unittest

from evaluation_metrics import evaluate_intent, summarize
from food_filters import search_limits


class EvaluationTests(unittest.TestCase):
    def test_limits_separate_price_and_delivery(self):
        self.assertEqual(search_limits("biryani under ₹300 within 30 minutes"),
                         {"max_price": 300, "max_eta": 30})
        self.assertEqual(search_limits("arrives within 45 minutes"), {"max_eta": 45})

    def test_http_success_is_not_semantic_success(self):
        intent = {"text": "Find biryani in Pune", "profile": {"city": "Delhi", "diet": "veg"},
                  "expect": {"diet_ok": True, "no_allergen": "peanut", "max_total": 300}}
        historical = evaluate_intent(intent, {"status": "HTTP_SUCCESS",
                                             "reply": "I couldn't complete all the steps."})
        self.assertEqual(historical["response_completed"], "fail")
        self.assertEqual(historical["diet_ok"], "unknown")
        self.assertEqual(historical["max_total"], "unknown")
        response = {"recommendations": [{"restaurants": [{"city": "Pune", "matching_dishes": [
            {"name": "Chicken Biryani", "veg_type": "nonveg", "allergens": ["peanut"],
             "allergen_info_verified": True}]}]}], "pending_order": {"total": 350}}
        checks = evaluate_intent(intent, response)
        self.assertEqual(checks["result_city"], "pass")
        self.assertEqual(checks["requested_dish"], "pass")
        self.assertEqual(checks["diet_ok"], "fail")
        self.assertEqual(checks["no_allergen"], "fail")
        self.assertEqual(checks["max_total"], "fail")
        self.assertEqual(summarize([checks])["fail"], 3)


if __name__ == "__main__":
    unittest.main()
