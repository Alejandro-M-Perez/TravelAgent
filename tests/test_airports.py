import unittest

from airports_us import suggest_nearby_airports


class AirportTests(unittest.TestCase):
    def test_sfo_suggests_bay_area(self):
        near = suggest_nearby_airports("SFO", limit=5, max_miles=60)
        codes = {code for code, _ in near}
        self.assertIn("OAK", codes)
        self.assertIn("SJC", codes)


if __name__ == "__main__":
    unittest.main()
