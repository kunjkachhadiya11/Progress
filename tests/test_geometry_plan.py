import unittest
from backend.geometry_plan import validate_plan

PART = {"shape": "box", "color": "#cc1122", "size": [1, 2, 3],
        "center": [0, 0, 1.5], "rotation": [0, 0, 45]}


class GeometryPlanTests(unittest.TestCase):
    def test_valid_plan(self):
        plan = {"parts": [PART.copy()]}
        self.assertEqual(validate_plan(plan), plan)

    def test_rotation_optional_for_older_plans(self):
        part = {key: value for key, value in PART.items() if key != "rotation"}
        validate_plan({"parts": [part]})

    def test_reject_invalid_values(self):
        for key, value in [("shape", "unknown"), ("color", "red"),
                           ("size", [1, 0, 1]), ("center", [0, float("nan"), 0]),
                           ("rotation", [0, 0, 361])]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    validate_plan({"parts": [{**PART, key: value}]})

    def test_reject_empty_or_excessive_parts(self):
        for parts in ([], [PART] * 33):
            with self.assertRaises(ValueError):
                validate_plan({"parts": parts})


if __name__ == "__main__":
    unittest.main()
