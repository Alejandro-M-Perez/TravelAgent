import unittest

import datetime as dt

from flight_finder import AmadeusProvider, FlightProvider, FlightsSkyProvider, SearchConfig, search_flights


class FlightFinderTests(unittest.TestCase):
    def test_search_finds_all_hacks(self):
        config = SearchConfig(
            origin="SFO",
            destination="LAX",
            depart_start="2026-03-01",
            depart_end="2026-03-01",
            return_start="2026-03-05",
            return_end="2026-03-05",
            provider="mock",
            data="data/sample_flights.json",
            nearby_origins="PHX",
            nearby_destinations="PHX",
            min_layover=90,
            max_layover=360,
            max_results=10,
        )

        all_results, best = search_flights(config)
        self.assertTrue(all_results)
        self.assertTrue(best)

        ticket_types = {i.ticket_type for i in all_results}
        self.assertIn("round_trip", ticket_types)
        self.assertIn("split_ticket", ticket_types)
        self.assertIn("self_transfer", ticket_types)

    def test_best_results_are_sorted_and_limited(self):
        config = SearchConfig(
            origin="SFO",
            destination="LAX",
            depart_start="2026-03-01",
            depart_end="2026-03-01",
            return_start="2026-03-05",
            return_end="2026-03-05",
            provider="mock",
            data="data/sample_flights.json",
            max_results=2,
        )

        _, best = search_flights(config)
        self.assertEqual(len(best), 2)

    def test_amadeus_param_builder(self):
        provider = AmadeusProvider(
            api_key="key",
            api_secret="secret",
            env="test",
            adults=1,
            cabin="ECONOMY",
            currency="USD",
        )
        params = provider._flight_offer_params(
            "SFO", "LAX", dt.date(2026, 3, 1), dt.date(2026, 3, 5)
        )
        self.assertEqual(params["originLocationCode"], "SFO")
        self.assertEqual(params["destinationLocationCode"], "LAX")
        self.assertEqual(params["departureDate"], "2026-03-01")
        self.assertEqual(params["returnDate"], "2026-03-05")
        self.assertEqual(params["adults"], 1)
        self.assertEqual(params["travelClass"], "ECONOMY")
        self.assertEqual(params["currencyCode"], "USD")
        self.assertEqual(params["nonStop"], "false")

    def test_flights_sky_parse(self):
        provider = FlightsSkyProvider(api_key="key")
        sample = {
            "itineraries": [
                {
                    "id": "abc",
                    "price": {"raw": 123.45},
                    "legs": [
                        {
                            "segments": [
                                {
                                    "origin": {"displayCode": "CDG"},
                                    "destination": {"displayCode": "MSY"},
                                    "departure": "2024-02-15T10:00:00",
                                    "arrival": "2024-02-15T12:00:00",
                                    "flightNumber": "123",
                                    "marketingCarrier": {"alternateId": "AF"},
                                }
                            ]
                        }
                    ],
                }
            ]
        }
        itins = provider._parse_itineraries(sample, "one_way")
        self.assertEqual(len(itins), 1)
        self.assertEqual(itins[0].price_usd, 123.45)
        self.assertEqual(itins[0].segments[0].origin, "CDG")

    def test_flights_sky_polling_uses_complete_data(self):
        class Dummy(FlightsSkyProvider):
            def __init__(self):
                super().__init__(api_key="key")
                self.calls = 0

            def _request(self, path: str, params: dict) -> dict:
                self.calls += 1
                if path == "/web/flights/search-one-way":
                    return {
                        "data": {
                            "context": {"status": "incomplete", "sessionId": "abc"},
                            "itineraries": [],
                        }
                    }
                if path == "/web/flights/search-incomplete":
                    return {
                        "data": {
                            "context": {"status": "complete", "sessionId": "abc"},
                            "itineraries": [
                                {
                                    "id": "x",
                                    "price": {"raw": 10},
                                    "legs": [
                                        {
                                            "segments": [
                                                {
                                                    "origin": {"displayCode": "SFO"},
                                                    "destination": {"displayCode": "LAX"},
                                                    "departure": "2024-02-15T10:00:00",
                                                    "arrival": "2024-02-15T12:00:00",
                                                    "flightNumber": "1",
                                                    "marketingCarrier": {"alternateId": "UA"},
                                                }
                                            ]
                                        }
                                    ],
                                }
                            ],
                        }
                    }
                return {"data": {}}

        provider = Dummy()
        itins = provider.search_one_way("SFO", "LAX", dt.date(2024, 2, 15))
        self.assertEqual(len(itins), 1)
        self.assertGreaterEqual(provider.calls, 2)

    def test_flights_sky_details_enrichment(self):
        class Dummy(FlightsSkyProvider):
            def __init__(self):
                super().__init__(api_key="key", fetch_details=True)

            def _request(self, path: str, params: dict) -> dict:
                if path == "/web/flights/search-one-way":
                    return {
                        "data": {
                            "context": {"status": "complete"},
                            "token": "tok",
                            "itineraries": [
                                {
                                    "id": "itin-1",
                                    "price": {"raw": 10},
                                    "legs": [
                                        {
                                            "segments": [
                                                {
                                                    "origin": {"displayCode": "SFO"},
                                                    "destination": {"displayCode": "LAX"},
                                                    "departure": "2024-02-15T10:00:00",
                                                    "arrival": "2024-02-15T12:00:00",
                                                    "flightNumber": "1",
                                                    "marketingCarrier": {"alternateId": "UA"},
                                                }
                                            ]
                                        }
                                    ],
                                }
                            ],
                        }
                    }
                if path == "/web/flights/details":
                    return {
                        "data": {
                            "itinerary": {
                                "pricingOptions": [
                                    {"agents": [{"name": "Kiwi.com"}]}
                                ]
                            },
                            "transferProtectionDetails": {"title": "Self transfer"},
                        }
                    }
                return {"data": {}}

        provider = Dummy()
        itins = provider.search_one_way("SFO", "LAX", dt.date(2024, 2, 15))
        self.assertIn("Kiwi.com", itins[0].notes)

    def test_api_call_limit(self):
        class Dummy(FlightProvider):
            def search_one_way(self, origin, destination, depart_date):
                self._consume_call()
                return []

        provider = Dummy()
        provider.set_call_budget(1)
        provider.search_one_way("SFO", "LAX", dt.date(2024, 2, 15))
        with self.assertRaises(RuntimeError):
            provider.search_one_way("SFO", "LAX", dt.date(2024, 2, 16))


if __name__ == "__main__":
    unittest.main()
