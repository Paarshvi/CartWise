import json
import unittest

from ml.basket_optimizer import select_candidate, optimize_basket


class TestBasketOptimizer(unittest.TestCase):

    def setUp(self):
        self.candidates = [
            {
                "product_name": "Milk A",
                "platform": "Zepto",
                "price": 30,
                "eta": "10 mins",
                "available": True
            },
            {
                "product_name": "Milk B",
                "platform": "Blinkit",
                "price": 25,
                "eta": "15 mins",
                "available": True
            },
            {
                "product_name": "Milk C",
                "platform": "Swiggy",
                "price": 35,
                "eta": "8 mins",
                "available": True
            }
        ]

    def test_cheapest_strategy(self):
        result = select_candidate(self.candidates, "cheapest")
        self.assertEqual(result["product_name"], "Milk B")

    def test_fastest_strategy(self):
        result = select_candidate(self.candidates, "fastest")
        self.assertEqual(result["product_name"], "Milk C")

    def test_best_value_strategy(self):
        result = select_candidate(self.candidates, "best_value")
        self.assertEqual(result["product_name"], "Milk B")

    def test_fastest_tie_breaks_by_price(self):
        candidates = [
            {
                "product_name": "Expensive Milk",
                "platform": "Zepto",
                "price": 85,
                "eta": "11 mins",
                "available": True
            },
            {
                "product_name": "Cheap Milk",
                "platform": "Blinkit",
                "price": 27,
                "eta": "11 mins",
                "available": True
            }
        ]

        result = select_candidate(candidates, "fastest")
        self.assertEqual(result["product_name"], "Cheap Milk")

    def test_missing_eta(self):
        candidates = [
            {
                "product_name": "Milk A",
                "platform": "Zepto",
                "price": 30,
                "eta": None,
                "available": True
            },
            {
                "product_name": "Milk B",
                "platform": "Blinkit",
                "price": 25,
                "eta": None,
                "available": True
            }
        ]

        self.assertEqual(
            select_candidate(candidates, "cheapest")["product_name"],
            "Milk B"
        )

        self.assertIsNone(
            select_candidate(candidates, "fastest")
        )

        self.assertEqual(
            select_candidate(candidates, "best_value")["product_name"],
            "Milk B"
        )

    def test_unavailable_product_is_excluded(self):
        candidates = [
            {
                "product_name": "Unavailable Milk",
                "platform": "Zepto",
                "price": 10,
                "eta": "5 mins",
                "available": False
            },
            {
                "product_name": "Available Milk",
                "platform": "Blinkit",
                "price": 30,
                "eta": "15 mins",
                "available": True
            }
        ]

        for strategy in ["cheapest", "fastest", "best_value"]:
            result = select_candidate(candidates, strategy)
            self.assertEqual(result["product_name"], "Available Milk")

    def test_empty_candidates(self):
        for strategy in ["cheapest", "fastest", "best_value"]:
            result = select_candidate([], strategy)
            self.assertIsNone(result)

    def test_multi_item_basket(self):
        candidate_groups = {
            "milk": [
                {
                    "product_name": "Milk A",
                    "platform": "Zepto",
                    "price": 30,
                    "eta": "10 mins",
                    "available": True
                },
                {
                    "product_name": "Milk B",
                    "platform": "Blinkit",
                    "price": 28,
                    "eta": "15 mins",
                    "available": True
                }
            ],
            "bread": [
                {
                    "product_name": "Bread A",
                    "platform": "Zepto",
                    "price": 40,
                    "eta": "10 mins",
                    "available": True
                },
                {
                    "product_name": "Bread B",
                    "platform": "Blinkit",
                    "price": 35,
                    "eta": "15 mins",
                    "available": True
                }
            ],
            "eggs": [
                {
                    "product_name": "Eggs A",
                    "platform": "Zepto",
                    "price": 60,
                    "eta": "10 mins",
                    "available": True
                },
                {
                    "product_name": "Eggs B",
                    "platform": "Blinkit",
                    "price": 55,
                    "eta": "15 mins",
                    "available": True
                }
            ]
        }

        result = optimize_basket(candidate_groups, "cheapest")

        self.assertEqual(len(result["items"]), 3)
        self.assertEqual(result["total_price"], 118.0)
        self.assertEqual(result["platform_count"], 1)
        self.assertTrue(result["complete"])

    def test_mixed_platform_basket(self):
        candidate_groups = {
            "milk": [
                {
                    "product_name": "Milk A",
                    "platform": "Zepto",
                    "price": 20,
                    "eta": "10 mins",
                    "available": True
                },
                {
                    "product_name": "Milk B",
                    "platform": "Blinkit",
                    "price": 30,
                    "eta": "15 mins",
                    "available": True
                }
            ],
            "bread": [
                {
                    "product_name": "Bread A",
                    "platform": "Zepto",
                    "price": 45,
                    "eta": "10 mins",
                    "available": True
                },
                {
                    "product_name": "Bread B",
                    "platform": "Blinkit",
                    "price": 25,
                    "eta": "15 mins",
                    "available": True
                }
            ]
        }

        result = optimize_basket(candidate_groups, "cheapest")

        self.assertEqual(result["total_price"], 45.0)
        self.assertEqual(result["platform_count"], 2)
        self.assertEqual(
            set(result["items"]["platform"]),
            {"Zepto", "Blinkit"}
        )

    def test_unavailable_basket_item(self):
        result = optimize_basket(
            {
                "milk": self.candidates,
                "eggs": []
            },
            "cheapest"
        )

        self.assertEqual(result["unavailable_items"], ["eggs"])
        self.assertFalse(result["complete"])
        self.assertEqual(len(result["items"]), 1)

    def test_json_serialization(self):
        result = optimize_basket(
            {"milk": self.candidates},
            "cheapest"
        )

        result["items"] = result["items"].to_dict(orient="records")

        serialized = json.dumps(result, allow_nan=False)

        self.assertIsInstance(serialized, str)


if __name__ == "__main__":
    unittest.main()
