#!/usr/bin/env python3
"""
Flight Finder
-------------
Finds best flights across multiple "hacks":
1) Provider round-trip offers
2) Split-ticket round-trip (mix/match outbound and inbound one-ways)
3) Self-transfer one-way (two separate tickets with a connection airport)
4) Nearby airports (user-supplied lists)

This file includes a mock provider for local testing and a REST provider
template you can adapt to any travel API.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import time
from typing import Dict, List, Optional, Tuple


DATE_FMT = "%Y-%m-%d"


@dataclasses.dataclass
class SearchConfig:
    origin: str
    destination: str
    depart_start: str
    depart_end: str
    return_start: str
    return_end: str
    min_stay: int = 1
    max_results: int = 5
    nearby_origins: str = ""
    nearby_destinations: str = ""
    min_layover: int = 90
    max_layover: int = 360
    provider: str = "mock"
    data: str = "data/sample_flights.json"
    api_base: str = ""
    one_way_endpoint: str = "/one-way"
    round_trip_endpoint: str = "/round-trip"
    adults: int = 1
    cabin: str = "ECONOMY"
    currency: str = "USD"
    rate_limit_s: float = 0.5
    token_cache: str = ".amadeus_token_cache.json"
    amadeus_credentials: str = ".amadeus_credentials.json"
    rapidapi_credentials: str = ".rapidapi_credentials.json"
    rapidapi_host: str = "flights-sky.p.rapidapi.com"
    rapidapi_market: str = "US"
    rapidapi_locale: str = "en-US"
    rapidapi_fetch_details: bool = False
    api_call_limit_per_provider: int = 0


@dataclasses.dataclass(frozen=True)
class Segment:
    origin: str
    destination: str
    depart: dt.datetime
    arrive: dt.datetime
    carrier: str
    flight_number: str

    @property
    def duration_minutes(self) -> int:
        return int((self.arrive - self.depart).total_seconds() / 60)


@dataclasses.dataclass(frozen=True)
class Itinerary:
    segments: Tuple[Segment, ...]
    price_usd: float
    provider: str
    ticket_type: str  # "round_trip", "one_way", "self_transfer", "split_ticket"
    notes: str = ""

    @property
    def origin(self) -> str:
        return self.segments[0].origin

    @property
    def destination(self) -> str:
        return self.segments[-1].destination

    @property
    def depart(self) -> dt.datetime:
        return self.segments[0].depart

    @property
    def arrive(self) -> dt.datetime:
        return self.segments[-1].arrive

    @property
    def duration_minutes(self) -> int:
        return int((self.arrive - self.depart).total_seconds() / 60)

    @property
    def stops(self) -> int:
        return max(0, len(self.segments) - 1)


class FlightProvider:
    name = "base"

    def search_one_way(
        self, origin: str, destination: str, depart_date: dt.date
    ) -> List[Itinerary]:
        raise NotImplementedError

    def search_round_trip(
        self, origin: str, destination: str, depart_date: dt.date, return_date: dt.date
    ) -> List[Itinerary]:
        return []

    def set_call_budget(self, budget: int) -> None:
        self._call_budget = budget

    def _consume_call(self) -> None:
        if getattr(self, "_call_budget", 0) <= 0:
            raise RuntimeError("API call budget exhausted for provider")
        self._call_budget -= 1


class MockProvider(FlightProvider):
    name = "mock"

    def __init__(self, data_path: str) -> None:
        self.data_path = data_path
        self._data = self._load_data()

    def _load_data(self) -> Dict[str, List[dict]]:
        if not os.path.exists(self.data_path):
            return {}
        with open(self.data_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _parse_segments(self, raw_segments: List[dict]) -> Tuple[Segment, ...]:
        segments = []
        for seg in raw_segments:
            segments.append(
                Segment(
                    origin=seg["origin"],
                    destination=seg["destination"],
                    depart=dt.datetime.fromisoformat(seg["depart"]),
                    arrive=dt.datetime.fromisoformat(seg["arrive"]),
                    carrier=seg.get("carrier", "XX"),
                    flight_number=seg.get("flight_number", "000"),
                )
            )
        return tuple(segments)

    def search_one_way(
        self, origin: str, destination: str, depart_date: dt.date
    ) -> List[Itinerary]:
        key = f"{origin}-{destination}-{depart_date.isoformat()}"
        flights = []
        for raw in self._data.get(key, []):
            segments = self._parse_segments(raw["segments"])
            flights.append(
                Itinerary(
                    segments=segments,
                    price_usd=float(raw["price_usd"]),
                    provider=self.name,
                    ticket_type="one_way",
                    notes=raw.get("notes", ""),
                )
            )
        return flights

    def search_round_trip(
        self, origin: str, destination: str, depart_date: dt.date, return_date: dt.date
    ) -> List[Itinerary]:
        key = f"{origin}-{destination}-{depart_date.isoformat()}-{return_date.isoformat()}"
        trips = []
        for raw in self._data.get(key, []):
            segments = self._parse_segments(raw["segments"])
            trips.append(
                Itinerary(
                    segments=segments,
                    price_usd=float(raw["price_usd"]),
                    provider=self.name,
                    ticket_type="round_trip",
                    notes=raw.get("notes", ""),
                )
            )
        return trips


class RESTProvider(FlightProvider):
    """
    Template for adapting a real travel API.
    Expects the API to return a list of offers with segments in a simple schema:
    {
      "price_usd": 123.45,
      "segments": [
        {"origin": "...", "destination": "...", "depart": "YYYY-MM-DDTHH:MM",
         "arrive": "YYYY-MM-DDTHH:MM", "carrier": "...", "flight_number": "..."}
      ]
    }
    """

    name = "rest"

    def __init__(
        self,
        base_url: str,
        api_key: Optional[str],
        one_way_endpoint: str = "/one-way",
        round_trip_endpoint: str = "/round-trip",
        timeout_s: int = 20,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.one_way_endpoint = one_way_endpoint
        self.round_trip_endpoint = round_trip_endpoint
        self.timeout_s = timeout_s

    def _request(self, path: str, params: dict) -> List[dict]:
        try:
            import requests  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "requests is required for RESTProvider. Install with: pip install requests"
            ) from exc

        self._consume_call()
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.base_url}{path}"
        resp = requests.get(url, params=params, headers=headers, timeout=self.timeout_s)
        resp.raise_for_status()
        data = resp.json()
        return data.get("offers", data)

    def _parse(self, offers: List[dict], ticket_type: str) -> List[Itinerary]:
        itins = []
        for raw in offers:
            segments = []
            for seg in raw["segments"]:
                segments.append(
                    Segment(
                        origin=seg["origin"],
                        destination=seg["destination"],
                        depart=dt.datetime.fromisoformat(seg["depart"]),
                        arrive=dt.datetime.fromisoformat(seg["arrive"]),
                        carrier=seg.get("carrier", "XX"),
                        flight_number=seg.get("flight_number", "000"),
                    )
                )
            itins.append(
                Itinerary(
                    segments=tuple(segments),
                    price_usd=float(raw["price_usd"]),
                    provider=self.name,
                    ticket_type=ticket_type,
                    notes=raw.get("notes", ""),
                )
            )
        return itins

    def search_one_way(
        self, origin: str, destination: str, depart_date: dt.date
    ) -> List[Itinerary]:
        offers = self._request(
            self.one_way_endpoint,
            {
                "origin": origin,
                "destination": destination,
                "depart_date": depart_date.isoformat(),
            },
        )
        return self._parse(offers, "one_way")

    def search_round_trip(
        self, origin: str, destination: str, depart_date: dt.date, return_date: dt.date
    ) -> List[Itinerary]:
        offers = self._request(
            self.round_trip_endpoint,
            {
                "origin": origin,
                "destination": destination,
                "depart_date": depart_date.isoformat(),
                "return_date": return_date.isoformat(),
            },
        )
        return self._parse(offers, "round_trip")


class AmadeusProvider(FlightProvider):
    name = "amadeus"

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        env: str = "test",
        adults: int = 1,
        cabin: str = "ECONOMY",
        currency: str = "USD",
        min_interval_s: float = 0.5,
        token_cache_path: str = ".amadeus_token_cache.json",
        timeout_s: int = 20,
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.env = env
        self.adults = adults
        self.cabin = cabin
        self.currency = currency
        self.min_interval_s = min_interval_s
        self.token_cache_path = token_cache_path
        self.timeout_s = timeout_s
        self._last_request_ts = 0.0

        if env == "production":
            self.base_url = "https://api.amadeus.com"
        else:
            self.base_url = "https://test.api.amadeus.com"

    def _load_cached_token(self) -> Optional[dict]:
        if not os.path.exists(self.token_cache_path):
            return None
        try:
            with open(self.token_cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return None
        if "access_token" not in data or "expires_at" not in data:
            return None
        if dt.datetime.utcnow().timestamp() >= float(data["expires_at"]):
            return None
        return data

    def _save_cached_token(self, token: dict) -> None:
        try:
            with open(self.token_cache_path, "w", encoding="utf-8") as f:
                json.dump(token, f)
        except Exception:
            pass

    def _rate_limit(self) -> None:
        now = dt.datetime.utcnow().timestamp()
        elapsed = now - self._last_request_ts
        if elapsed < self.min_interval_s:
            delay = self.min_interval_s - elapsed
            time.sleep(delay)
        self._last_request_ts = dt.datetime.utcnow().timestamp()

    def _get_token(self) -> str:
        cached = self._load_cached_token()
        if cached:
            return cached["access_token"]

        try:
            import requests  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "requests is required for AmadeusProvider. Install with: pip install requests"
            ) from exc

        self._consume_call()
        self._rate_limit()
        url = f"{self.base_url}/v1/security/oauth2/token"
        resp = requests.post(
            url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.api_secret,
            },
            timeout=self.timeout_s,
        )
        resp.raise_for_status()
        payload = resp.json()
        access_token = payload["access_token"]
        expires_in = int(payload.get("expires_in", 1800))
        token = {
            "access_token": access_token,
            "expires_at": dt.datetime.utcnow().timestamp() + max(60, expires_in - 60),
        }
        self._save_cached_token(token)
        return access_token

    def _request(self, path: str, params: dict) -> List[dict]:
        try:
            import requests  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "requests is required for AmadeusProvider. Install with: pip install requests"
            ) from exc

        self._consume_call()
        self._rate_limit()
        token = self._get_token()
        headers = {"Authorization": f"Bearer {token}"}
        url = f"{self.base_url}{path}"
        resp = requests.get(url, params=params, headers=headers, timeout=self.timeout_s)
        try:
            resp.raise_for_status()
        except Exception as exc:
            detail = resp.text[:1000] if resp is not None else ""
            raise RuntimeError(
                f"Amadeus API error {resp.status_code if resp else 'unknown'}: {detail}"
            ) from exc
        data = resp.json()
        return data.get("data", [])

    def _flight_offer_params(
        self,
        origin: str,
        destination: str,
        depart_date: dt.date,
        return_date: Optional[dt.date],
    ) -> dict:
        params = {
            "originLocationCode": origin,
            "destinationLocationCode": destination,
            "departureDate": depart_date.isoformat(),
            "adults": self.adults,
            "travelClass": self.cabin,
            "currencyCode": self.currency,
            "nonStop": "false",
            "max": 50,
        }
        if return_date:
            params["returnDate"] = return_date.isoformat()
        return params

    def _parse_offers(self, offers: List[dict], ticket_type: str) -> List[Itinerary]:
        itins: List[Itinerary] = []
        for offer in offers:
            segments: List[Segment] = []
            for itinerary in offer.get("itineraries", []):
                for seg in itinerary.get("segments", []):
                    segments.append(
                        Segment(
                            origin=seg["departure"]["iataCode"],
                            destination=seg["arrival"]["iataCode"],
                            depart=dt.datetime.fromisoformat(seg["departure"]["at"]),
                            arrive=dt.datetime.fromisoformat(seg["arrival"]["at"]),
                            carrier=seg.get("carrierCode", "XX"),
                            flight_number=seg.get("number", "000"),
                        )
                    )
            price = float(offer["price"]["grandTotal"])
            itins.append(
                Itinerary(
                    segments=tuple(segments),
                    price_usd=price,
                    provider=self.name,
                    ticket_type=ticket_type,
                    notes=f"Amadeus offer {offer.get('id','')}",
                )
            )
        return itins

    def search_one_way(
        self, origin: str, destination: str, depart_date: dt.date
    ) -> List[Itinerary]:
        offers = self._request(
            "/v2/shopping/flight-offers",
            self._flight_offer_params(origin, destination, depart_date, None),
        )
        return self._parse_offers(offers, "one_way")

    def search_round_trip(
        self, origin: str, destination: str, depart_date: dt.date, return_date: dt.date
    ) -> List[Itinerary]:
        offers = self._request(
            "/v2/shopping/flight-offers",
            self._flight_offer_params(origin, destination, depart_date, return_date),
        )
        return self._parse_offers(offers, "round_trip")


class FlightsSkyProvider(FlightProvider):
    name = "flights_sky"

    def __init__(
        self,
        api_key: str,
        host: str = "flights-sky.p.rapidapi.com",
        base_url: str = "https://flights-sky.p.rapidapi.com",
        market: str = "US",
        locale: str = "en-US",
        currency: str = "USD",
        adults: int = 1,
        cabin: str = "economy",
        min_interval_s: float = 0.5,
        timeout_s: int = 20,
        fetch_details: bool = False,
    ) -> None:
        self.api_key = api_key
        self.host = host
        self.base_url = base_url.rstrip("/")
        self.market = market
        self.locale = locale
        self.currency = currency
        self.adults = adults
        self.cabin = cabin.lower()
        self.min_interval_s = min_interval_s
        self.timeout_s = timeout_s
        self.fetch_details = fetch_details
        self._last_request_ts = 0.0

    def _rate_limit(self) -> None:
        now = dt.datetime.utcnow().timestamp()
        elapsed = now - self._last_request_ts
        if elapsed < self.min_interval_s:
            time.sleep(self.min_interval_s - elapsed)
        self._last_request_ts = dt.datetime.utcnow().timestamp()

    def _request(self, path: str, params: dict) -> dict:
        try:
            import requests  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "requests is required for FlightsSkyProvider. Install with: pip install requests"
            ) from exc

        self._consume_call()
        self._rate_limit()
        headers = {"x-rapidapi-key": self.api_key, "x-rapidapi-host": self.host}
        url = f"{self.base_url}{path}"
        resp = requests.get(url, params=params, headers=headers, timeout=self.timeout_s)
        try:
            resp.raise_for_status()
        except Exception as exc:
            detail = resp.text[:1000] if resp is not None else ""
            raise RuntimeError(
                f"FlightsSky API error {resp.status_code if resp else 'unknown'}: {detail}"
            ) from exc
        return resp.json()

    def _fetch_complete(self, path: str, params: dict) -> dict:
        resp = self._request(path, params)
        data = resp.get("data", {})
        context = data.get("context", {})
        status = context.get("status")
        session_id = context.get("sessionId")
        if status != "incomplete" or not session_id:
            return data

        # Poll for completion
        for _ in range(6):
            poll_params = {
                "sessionId": session_id,
                "market": self.market,
                "locale": self.locale,
                "currency": self.currency,
            }
            poll_resp = self._request("/web/flights/search-incomplete", poll_params)
            poll_data = poll_resp.get("data", {})
            poll_context = poll_data.get("context", {})
            if poll_context.get("status") == "complete":
                return poll_data
            time.sleep(1.0)
        return data

    def _parse_itineraries(self, data: dict, ticket_type: str) -> List[Itinerary]:
        itins: List[Itinerary] = []
        for itin in data.get("itineraries", []):
            itin_id = itin.get("id", "")
            segments: List[Segment] = []
            for leg in itin.get("legs", []):
                for seg in leg.get("segments", []):
                    carrier = seg.get("marketingCarrier", {}).get("alternateId", "XX")
                    segments.append(
                        Segment(
                            origin=seg["origin"]["displayCode"],
                            destination=seg["destination"]["displayCode"],
                            depart=dt.datetime.fromisoformat(seg["departure"]),
                            arrive=dt.datetime.fromisoformat(seg["arrival"]),
                            carrier=carrier if carrier else "XX",
                            flight_number=str(seg.get("flightNumber", "000")),
                        )
                    )
            price = float(itin.get("price", {}).get("raw", 0.0))
            itins.append(
                Itinerary(
                    segments=tuple(segments),
                    price_usd=price,
                    provider=self.name,
                    ticket_type=ticket_type,
                    notes=f"Flights-Sky itinerary {itin_id}".strip(),
                )
            )
        return itins

    def _details(self, token: str, itinerary_id: str) -> dict:
        return self._request(
            "/web/flights/details",
            {
                "token": token,
                "itineraryId": itinerary_id,
                "market": self.market,
                "locale": self.locale,
                "currency": self.currency,
            },
        )

    def _enrich_with_details(self, itins: List[Itinerary], token: str) -> List[Itinerary]:
        enriched: List[Itinerary] = []
        for itin in itins:
            itinerary_id = itin.notes.split()[-1] if itin.notes else ""
            if not itinerary_id:
                enriched.append(itin)
                continue
            details = self._details(token, itinerary_id)
            data = details.get("data", {})
            itinerary = data.get("itinerary", {})
            pricing = itinerary.get("pricingOptions", [])
            agent_name = ""
            if pricing:
                agents = pricing[0].get("agents", [])
                if agents:
                    agent_name = agents[0].get("name", "")
            transfer = data.get("transferProtectionDetails", {}).get("title", "")
            extra_notes = []
            if agent_name:
                extra_notes.append(f"Agent: {agent_name}")
            if transfer:
                extra_notes.append(transfer)
            notes = itin.notes
            if extra_notes:
                notes = f"{notes} | " + "; ".join(extra_notes)
            enriched.append(
                Itinerary(
                    segments=itin.segments,
                    price_usd=itin.price_usd,
                    provider=itin.provider,
                    ticket_type=itin.ticket_type,
                    notes=notes,
                )
            )
        return enriched

    def _search(self, path: str, params: dict, ticket_type: str) -> List[Itinerary]:
        data = self._fetch_complete(path, params)
        itins = self._parse_itineraries(data, ticket_type)
        token = data.get("token")
        if self.fetch_details and token and itins:
            try:
                itins = self._enrich_with_details(itins, token)
            except Exception:
                pass
        return itins

    def search_one_way(
        self, origin: str, destination: str, depart_date: dt.date
    ) -> List[Itinerary]:
        params = {
            "fromEntityId": origin,
            "toEntityId": destination,
            "departDate": depart_date.isoformat(),
            "market": self.market,
            "locale": self.locale,
            "currency": self.currency,
            "adults": self.adults,
            "cabinClass": self.cabin,
        }
        return self._search("/web/flights/search-one-way", params, "one_way")

    def search_round_trip(
        self, origin: str, destination: str, depart_date: dt.date, return_date: dt.date
    ) -> List[Itinerary]:
        params = {
            "fromEntityId": origin,
            "toEntityId": destination,
            "departDate": depart_date.isoformat(),
            "returnDate": return_date.isoformat(),
            "market": self.market,
            "locale": self.locale,
            "currency": self.currency,
            "adults": self.adults,
            "cabinClass": self.cabin,
        }
        return self._search("/web/flights/search-roundtrip", params, "round_trip")

def parse_date(value: str) -> dt.date:
    return dt.datetime.strptime(value, DATE_FMT).date()


def date_range(start: dt.date, end: dt.date) -> List[dt.date]:
    if end < start:
        return []
    days = (end - start).days
    return [start + dt.timedelta(days=i) for i in range(days + 1)]


def combine_split_round_trip(
    outbound: List[Itinerary], inbound: List[Itinerary]
) -> List[Itinerary]:
    results = []
    for o in outbound:
        for i in inbound:
            if o.destination != i.origin:
                continue
            if i.depart.date() <= o.depart.date():
                continue
            segments = o.segments + i.segments
            results.append(
                Itinerary(
                    segments=segments,
                    price_usd=o.price_usd + i.price_usd,
                    provider=f"{o.provider}+{i.provider}",
                    ticket_type="split_ticket",
                    notes="Split-ticket round trip",
                )
            )
    return results


def self_transfer_options(
    one_ways: List[Itinerary],
    min_layover_min: int,
    max_layover_min: int,
) -> List[Itinerary]:
    results = []
    by_origin: Dict[str, List[Itinerary]] = {}
    for itin in one_ways:
        by_origin.setdefault(itin.origin, []).append(itin)

    for first in one_ways:
        connections = by_origin.get(first.destination, [])
        for second in connections:
            if second.depart <= first.arrive:
                continue
            layover = int((second.depart - first.arrive).total_seconds() / 60)
            if layover < min_layover_min or layover > max_layover_min:
                continue
            segments = first.segments + second.segments
            results.append(
                Itinerary(
                    segments=segments,
                    price_usd=first.price_usd + second.price_usd,
                    provider=f"{first.provider}+{second.provider}",
                    ticket_type="self_transfer",
                    notes=f"Self-transfer in {first.destination} (layover {layover} min)",
                )
            )
    return results


def score_itinerary(itin: Itinerary) -> float:
    price = itin.price_usd
    duration = itin.duration_minutes
    stops = itin.stops
    risk = 0.0
    if itin.ticket_type in {"self_transfer", "split_ticket"}:
        risk += 75.0
    return price + duration * 0.06 + stops * 40 + risk


def pick_best(itins: List[Itinerary], limit: int) -> List[Itinerary]:
    ranked = sorted(itins, key=lambda i: (score_itinerary(i), i.price_usd, i.duration_minutes))
    return ranked[:limit]


def format_itinerary(itin: Itinerary) -> str:
    segs = " | ".join(
        f"{s.origin}-{s.destination} {s.depart.strftime('%m-%d %H:%M')}-{s.arrive.strftime('%H:%M')}"
        for s in itin.segments
    )
    return (
        f"${itin.price_usd:.2f} | {itin.ticket_type} | {itin.provider} | "
        f"{itin.duration_minutes}m | {itin.stops} stops | {segs} | {itin.notes}"
    )


def build_providers(args: object) -> List[FlightProvider]:
    providers: List[FlightProvider] = []
    if args.provider == "mock":
        providers.append(MockProvider(args.data))
    elif args.provider == "rest":
        api_key = os.environ.get("TRAVEL_API_KEY")
        if not args.api_base:
            raise ValueError("--api-base is required for REST provider")
        providers.append(
            RESTProvider(
                base_url=args.api_base,
                api_key=api_key,
                one_way_endpoint=args.one_way_endpoint,
                round_trip_endpoint=args.round_trip_endpoint,
            )
        )
    elif args.provider == "amadeus":
        api_key = os.environ.get("AMADEUS_API_KEY")
        api_secret = os.environ.get("AMADEUS_API_SECRET")
        env = os.environ.get("AMADEUS_ENV", "test")
        if (not api_key or not api_secret) and getattr(args, "amadeus_credentials", ""):
            cred_path = args.amadeus_credentials
            if os.path.exists(cred_path):
                try:
                    with open(cred_path, "r", encoding="utf-8") as f:
                        creds = json.load(f)
                    api_key = api_key or creds.get("api_key")
                    api_secret = api_secret or creds.get("api_secret")
                except Exception:
                    pass
        if not api_key or not api_secret:
            raise ValueError(
                "Set AMADEUS_API_KEY and AMADEUS_API_SECRET or provide --amadeus-credentials"
            )
        providers.append(
            AmadeusProvider(
                api_key=api_key,
                api_secret=api_secret,
                env=env,
                adults=args.adults,
                cabin=args.cabin,
                currency=args.currency,
                min_interval_s=args.rate_limit_s,
                token_cache_path=args.token_cache,
            )
        )
    elif args.provider == "flights_sky":
        api_key = os.environ.get("RAPIDAPI_KEY")
        if not api_key and getattr(args, "rapidapi_credentials", ""):
            cred_path = args.rapidapi_credentials
            if os.path.exists(cred_path):
                try:
                    with open(cred_path, "r", encoding="utf-8") as f:
                        creds = json.load(f)
                    api_key = api_key or creds.get("api_key")
                except Exception:
                    pass
        if not api_key:
            raise ValueError(
                "Set RAPIDAPI_KEY or provide --rapidapi-credentials with api_key"
            )
        providers.append(
            FlightsSkyProvider(
                api_key=api_key,
                host=args.rapidapi_host,
                market=args.rapidapi_market,
                locale=args.rapidapi_locale,
                currency=args.currency,
                adults=args.adults,
                cabin=args.cabin.lower(),
                min_interval_s=args.rate_limit_s,
                fetch_details=args.rapidapi_details,
            )
        )
    else:
        raise ValueError(f"Unknown provider: {args.provider}")
    call_limit = getattr(args, "api_call_limit_per_provider", 0)
    if call_limit and call_limit > 0:
        for provider in providers:
            if isinstance(provider, FlightProvider) and not isinstance(provider, MockProvider):
                provider.set_call_budget(call_limit)
    return providers


def search_flights(config: SearchConfig) -> Tuple[List[Itinerary], List[Itinerary]]:
    providers = build_providers(config)

    origin_set = [config.origin] + [o for o in config.nearby_origins.split(",") if o]
    dest_set = [config.destination] + [
        d for d in config.nearby_destinations.split(",") if d
    ]

    depart_dates = date_range(parse_date(config.depart_start), parse_date(config.depart_end))
    return_dates = date_range(parse_date(config.return_start), parse_date(config.return_end))

    round_trip_results: List[Itinerary] = []
    one_way_out: List[Itinerary] = []
    one_way_in: List[Itinerary] = []
    all_one_way: List[Itinerary] = []

    for provider in providers:
        for origin in origin_set:
            for dest in dest_set:
                for d in depart_dates:
                    one_way_out.extend(provider.search_one_way(origin, dest, d))
                for r in return_dates:
                    one_way_in.extend(provider.search_one_way(dest, origin, r))

                for d in depart_dates:
                    for r in return_dates:
                        if (r - d).days < config.min_stay:
                            continue
                        round_trip_results.extend(
                            provider.search_round_trip(origin, dest, d, r)
                        )

    all_one_way.extend(one_way_out)
    all_one_way.extend(one_way_in)

    split_ticket_results = combine_split_round_trip(one_way_out, one_way_in)
    self_transfer_results = self_transfer_options(
        all_one_way, config.min_layover, config.max_layover
    )

    all_results = round_trip_results + split_ticket_results + self_transfer_results
    best = pick_best(all_results, config.max_results)
    return all_results, best


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Find best flights using multiple hacks.")
    parser.add_argument("--origin", required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--depart-start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--depart-end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--return-start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--return-end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--min-stay", type=int, default=1, help="Minimum days between depart and return")
    parser.add_argument("--max-results", type=int, default=5)
    parser.add_argument("--nearby-origins", default="", help="Comma-separated airport codes")
    parser.add_argument("--nearby-destinations", default="", help="Comma-separated airport codes")
    parser.add_argument("--min-layover", type=int, default=90, help="Minutes")
    parser.add_argument("--max-layover", type=int, default=360, help="Minutes")
    parser.add_argument("--provider", default="amadeus", choices=["mock", "rest", "amadeus", "flights_sky"])
    parser.add_argument("--data", default="data/sample_flights.json", help="Mock data file")
    parser.add_argument("--api-base", default="")
    parser.add_argument("--one-way-endpoint", default="/one-way")
    parser.add_argument("--round-trip-endpoint", default="/round-trip")
    parser.add_argument("--adults", type=int, default=1)
    parser.add_argument("--cabin", default="ECONOMY", choices=["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"])
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--rate-limit-s", type=float, default=0.5, help="Minimum seconds between API requests")
    parser.add_argument("--token-cache", default=".amadeus_token_cache.json")
    parser.add_argument("--amadeus-credentials", default=".amadeus_credentials.json", help="JSON with api_key/api_secret")
    parser.add_argument("--rapidapi-credentials", default=".rapidapi_credentials.json", help="JSON with api_key")
    parser.add_argument("--rapidapi-host", default="flights-sky.p.rapidapi.com")
    parser.add_argument("--rapidapi-market", default="US")
    parser.add_argument("--rapidapi-locale", default="en-US")
    parser.add_argument("--rapidapi-details", action="store_true", help="Fetch per-itinerary details")
    parser.add_argument("--api-call-limit", type=int, default=0, help="Max API calls per provider (0=unlimited)")
    args = parser.parse_args(argv)

    config = SearchConfig(
        origin=args.origin,
        destination=args.destination,
        depart_start=args.depart_start,
        depart_end=args.depart_end,
        return_start=args.return_start,
        return_end=args.return_end,
        min_stay=args.min_stay,
        max_results=args.max_results,
        nearby_origins=args.nearby_origins,
        nearby_destinations=args.nearby_destinations,
        min_layover=args.min_layover,
        max_layover=args.max_layover,
        provider=args.provider,
        data=args.data,
        api_base=args.api_base,
        one_way_endpoint=args.one_way_endpoint,
        round_trip_endpoint=args.round_trip_endpoint,
        adults=args.adults,
        cabin=args.cabin,
        currency=args.currency,
        rate_limit_s=args.rate_limit_s,
        token_cache=args.token_cache,
        amadeus_credentials=args.amadeus_credentials,
        rapidapi_credentials=args.rapidapi_credentials,
        rapidapi_host=args.rapidapi_host,
        rapidapi_market=args.rapidapi_market,
        rapidapi_locale=args.rapidapi_locale,
        rapidapi_fetch_details=args.rapidapi_details,
        api_call_limit_per_provider=args.api_call_limit,
    )

    _, best = search_flights(config)

    if not best:
        print("No results found.")
        return 0

    print("Top results:")
    for itin in best:
        print(format_itinerary(itin))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
