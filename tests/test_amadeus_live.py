import os
import unittest
import datetime as dt

from flight_finder import AmadeusProvider


class AmadeusLiveTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("AMADEUS_LIVE_TEST") == "1",
        "Set AMADEUS_LIVE_TEST=1 to run live Amadeus tests",
    )
    def test_amadeus_returns_error_on_invalid_airport(self):
        api_key = os.environ.get("AMADEUS_API_KEY", "")
        api_secret = os.environ.get("AMADEUS_API_SECRET", "")
        if not api_key or not api_secret:
            self.skipTest("Missing AMADEUS_API_KEY/AMADEUS_API_SECRET")

        provider = AmadeusProvider(
            api_key=api_key,
            api_secret=api_secret,
            env=os.environ.get("AMADEUS_ENV", "test"),
        )

        with self.assertRaises(RuntimeError) as ctx:
            provider.search_one_way("XXX", "YYY", dt.date(2026, 3, 1))

        self.assertIn("Amadeus API error", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
