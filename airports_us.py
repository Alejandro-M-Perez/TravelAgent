from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

# Major US airports with approximate coordinates (lat, lon).
# Extend or replace this list with a full dataset if needed.
AIRPORTS: List[dict] = [
    {"code": "ATL", "city": "Atlanta", "state": "GA", "lat": 33.6407, "lon": -84.4277},
    {"code": "LAX", "city": "Los Angeles", "state": "CA", "lat": 33.9416, "lon": -118.4085},
    {"code": "ORD", "city": "Chicago", "state": "IL", "lat": 41.9742, "lon": -87.9073},
    {"code": "DFW", "city": "Dallas-Fort Worth", "state": "TX", "lat": 32.8998, "lon": -97.0403},
    {"code": "DEN", "city": "Denver", "state": "CO", "lat": 39.8561, "lon": -104.6737},
    {"code": "JFK", "city": "New York", "state": "NY", "lat": 40.6413, "lon": -73.7781},
    {"code": "SFO", "city": "San Francisco", "state": "CA", "lat": 37.6213, "lon": -122.3790},
    {"code": "SEA", "city": "Seattle", "state": "WA", "lat": 47.4502, "lon": -122.3088},
    {"code": "LAS", "city": "Las Vegas", "state": "NV", "lat": 36.0840, "lon": -115.1537},
    {"code": "MCO", "city": "Orlando", "state": "FL", "lat": 28.4312, "lon": -81.3081},
    {"code": "MIA", "city": "Miami", "state": "FL", "lat": 25.7959, "lon": -80.2870},
    {"code": "CLT", "city": "Charlotte", "state": "NC", "lat": 35.2140, "lon": -80.9431},
    {"code": "PHX", "city": "Phoenix", "state": "AZ", "lat": 33.4353, "lon": -112.0059},
    {"code": "IAH", "city": "Houston", "state": "TX", "lat": 29.9902, "lon": -95.3368},
    {"code": "EWR", "city": "Newark", "state": "NJ", "lat": 40.6895, "lon": -74.1745},
    {"code": "BOS", "city": "Boston", "state": "MA", "lat": 42.3656, "lon": -71.0096},
    {"code": "MSP", "city": "Minneapolis", "state": "MN", "lat": 44.8848, "lon": -93.2223},
    {"code": "DTW", "city": "Detroit", "state": "MI", "lat": 42.2162, "lon": -83.3554},
    {"code": "PHL", "city": "Philadelphia", "state": "PA", "lat": 39.8744, "lon": -75.2424},
    {"code": "LGA", "city": "New York", "state": "NY", "lat": 40.7769, "lon": -73.8740},
    {"code": "BWI", "city": "Baltimore", "state": "MD", "lat": 39.1774, "lon": -76.6684},
    {"code": "IAD", "city": "Washington", "state": "VA", "lat": 38.9531, "lon": -77.4565},
    {"code": "DCA", "city": "Washington", "state": "VA", "lat": 38.8512, "lon": -77.0402},
    {"code": "SLC", "city": "Salt Lake City", "state": "UT", "lat": 40.7899, "lon": -111.9791},
    {"code": "PDX", "city": "Portland", "state": "OR", "lat": 45.5887, "lon": -122.5975},
    {"code": "SAN", "city": "San Diego", "state": "CA", "lat": 32.7338, "lon": -117.1933},
    {"code": "TPA", "city": "Tampa", "state": "FL", "lat": 27.9755, "lon": -82.5332},
    {"code": "FLL", "city": "Fort Lauderdale", "state": "FL", "lat": 26.0726, "lon": -80.1527},
    {"code": "MDW", "city": "Chicago", "state": "IL", "lat": 41.7868, "lon": -87.7522},
    {"code": "AUS", "city": "Austin", "state": "TX", "lat": 30.1975, "lon": -97.6664},
    {"code": "BNA", "city": "Nashville", "state": "TN", "lat": 36.1245, "lon": -86.6782},
    {"code": "RDU", "city": "Raleigh", "state": "NC", "lat": 35.8801, "lon": -78.7880},
    {"code": "HOU", "city": "Houston", "state": "TX", "lat": 29.6454, "lon": -95.2789},
    {"code": "DAL", "city": "Dallas", "state": "TX", "lat": 32.8471, "lon": -96.8517},
    {"code": "MSY", "city": "New Orleans", "state": "LA", "lat": 29.9934, "lon": -90.2580},
    {"code": "STL", "city": "St. Louis", "state": "MO", "lat": 38.7487, "lon": -90.3700},
    {"code": "OAK", "city": "Oakland", "state": "CA", "lat": 37.7126, "lon": -122.2197},
    {"code": "SJC", "city": "San Jose", "state": "CA", "lat": 37.3639, "lon": -121.9289},
    {"code": "SMF", "city": "Sacramento", "state": "CA", "lat": 38.6951, "lon": -121.5908},
    {"code": "SNA", "city": "Santa Ana", "state": "CA", "lat": 33.6757, "lon": -117.8682},
    {"code": "ONT", "city": "Ontario", "state": "CA", "lat": 34.0559, "lon": -117.6005},
    {"code": "BUR", "city": "Burbank", "state": "CA", "lat": 34.2007, "lon": -118.3587},
    {"code": "LGB", "city": "Long Beach", "state": "CA", "lat": 33.8177, "lon": -118.1516},
    {"code": "HNL", "city": "Honolulu", "state": "HI", "lat": 21.3187, "lon": -157.9225},
    {"code": "ANC", "city": "Anchorage", "state": "AK", "lat": 61.1743, "lon": -149.9985},
    {"code": "MKE", "city": "Milwaukee", "state": "WI", "lat": 42.9472, "lon": -87.8966},
    {"code": "CLE", "city": "Cleveland", "state": "OH", "lat": 41.4117, "lon": -81.8498},
    {"code": "PIT", "city": "Pittsburgh", "state": "PA", "lat": 40.4915, "lon": -80.2329},
    {"code": "CMH", "city": "Columbus", "state": "OH", "lat": 39.9980, "lon": -82.8919},
    {"code": "IND", "city": "Indianapolis", "state": "IN", "lat": 39.7173, "lon": -86.2944},
    {"code": "MCI", "city": "Kansas City", "state": "MO", "lat": 39.2976, "lon": -94.7139},
    {"code": "SAT", "city": "San Antonio", "state": "TX", "lat": 29.5337, "lon": -98.4698},
    {"code": "SDF", "city": "Louisville", "state": "KY", "lat": 38.1744, "lon": -85.7360},
    {"code": "CVG", "city": "Cincinnati", "state": "OH", "lat": 39.0488, "lon": -84.6678},
    {"code": "RSW", "city": "Fort Myers", "state": "FL", "lat": 26.5362, "lon": -81.7552},
    {"code": "PBI", "city": "West Palm Beach", "state": "FL", "lat": 26.6832, "lon": -80.0956},
    {"code": "JAX", "city": "Jacksonville", "state": "FL", "lat": 30.4941, "lon": -81.6879},
]


AIRPORT_INDEX: Dict[str, dict] = {a["code"]: a for a in AIRPORTS}


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.8
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def suggest_nearby_airports(
    code: str, limit: int = 5, max_miles: float = 300
) -> List[Tuple[str, float]]:
    code = code.strip().upper()
    if code not in AIRPORT_INDEX:
        return []
    origin = AIRPORT_INDEX[code]
    results: List[Tuple[str, float]] = []
    for airport in AIRPORTS:
        if airport["code"] == code:
            continue
        distance = haversine_miles(
            origin["lat"], origin["lon"], airport["lat"], airport["lon"]
        )
        if distance <= max_miles:
            results.append((airport["code"], distance))
    results.sort(key=lambda x: x[1])
    return results[:limit]
