# TravelAgent Flight Finder

Flight search comparison tool with multiple providers, "flight hacks," and a guided GUI.

Note: This is a test project made 100% with Codex.

This repo currently supports:
- Amadeus (official API, OAuth + token caching)
- Flights-Sky via RapidAPI (Skyscanner-like web API, with polling and optional details)
- REST (your custom API)
- Mock data (local JSON for testing)

It compares:
- Provider round-trip offers
- Split-ticket round-trip (mix/match outbound and inbound one-ways)
- Self-transfer connections (two separate tickets on the same day)

## Project Structure
- `flight_finder.py`: core search logic + providers
- `flight_finder_gui.py`: Tkinter GUI (wizard flow)
- `airports_us.py`: US airport list + nearby-airport suggestions
- `data/sample_flights.json`: mock data
- `tests/`: unit tests
- `scripts/bootstrap_venv.sh`: create a local venv and install deps
- `.amadeus_credentials.json`: local credentials (git-ignored)
- `.rapidapi_credentials.json`: local credentials (git-ignored)

## Quick Start
### 1) Setup venv
```bash
./scripts/bootstrap_venv.sh
```

### 2) Run GUI
```bash
python3 flight_finder_gui.py
```

### 3) Run CLI (mock)
```bash
python3 flight_finder.py \
  --provider mock \
  --origin SFO \
  --destination LAX \
  --depart-start 2026-03-01 \
  --depart-end 2026-03-01 \
  --return-start 2026-03-05 \
  --return-end 2026-03-05
```

## Providers
### Amadeus (default)
Set env vars or use `.amadeus_credentials.json`:
```bash
export AMADEUS_API_KEY="..."
export AMADEUS_API_SECRET="..."
export AMADEUS_ENV="test"  # or production
```

### Flights-Sky (RapidAPI)
Create `.rapidapi_credentials.json`:
```json
{
  "api_key": "YOUR_RAPIDAPI_KEY"
}
```
Optional: enable details fetch (slower)
```bash
python3 flight_finder.py --provider flights_sky --rapidapi-details ...
```

### REST (custom API)
```bash
export TRAVEL_API_KEY="..."
python3 flight_finder.py --provider rest --api-base https://your-api.example ...
```

## Key Features
- Nearby airport suggestions (US list by distance)
- Flexible date range search
- Split-ticket and self-transfer comparison
- API call limits per provider (`--api-call-limit 5`)
- Verbose GUI logs with status line

## Tests
```bash
python3 -m unittest discover -s tests
```

Optional GUI checks (on a machine with display):
```bash
REQUIRE_GUI_DEPS=1 REQUIRE_GUI_DISPLAY=1 python3 -m unittest tests.test_gui_smoke
```

## Notes on Pricing
Prices are total for all travelers. The GUI header reflects this.

## To Do / Ideas / Next
- Flights-Sky: expose `stops`, `sort`, `airlines`, `includeNearbyAirports` options in GUI/CLI.
- Flights-Sky: add optional cookie support for captcha/slow latency.
- Amadeus: add non-stop toggle and max price filters.
- Add full US airport dataset (FAA) for better nearby suggestions.
- Add cached response layer (disk or memory) to reduce API usage.
- Add multi-provider search (run all providers and merge results).
- Add booking deep links in results (when available).
- Add exporting results to CSV.
- Add progress bar for long searches.
- Add one-way vs round-trip mode in GUI (simplify when one-way).

## Security / Secrets
Never commit API keys. Use the credential JSON files or env vars:
- `.amadeus_credentials.json`
- `.rapidapi_credentials.json`
Both are git-ignored.
