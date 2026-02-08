#!/usr/bin/env python3
import os
import tkinter as tk
from tkinter import ttk, messagebox

from airports_us import AIRPORT_INDEX, suggest_nearby_airports
from flight_finder import SearchConfig, format_itinerary, search_flights

try:
    from tkcalendar import DateEntry
except Exception:
    DateEntry = None


def build_app() -> tk.Tk:
    root = tk.Tk()
    root.title("Flight Finder")
    root.geometry("980x720")

    main = ttk.Frame(root, padding=12)
    main.pack(fill=tk.BOTH, expand=True)

    form = ttk.Frame(main)
    form.pack(fill=tk.BOTH, expand=False)

    def add_row(parent: ttk.Frame, row: int, label: str, widget: ttk.Widget) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=2)
        widget.grid(row=row, column=1, sticky="we", padx=4, pady=2)

    origin_var = tk.StringVar(value="SFO")
    dest_var = tk.StringVar(value="LAX")
    depart_start_var = tk.StringVar(value="2026-03-01")
    depart_end_var = tk.StringVar(value="2026-03-01")
    return_start_var = tk.StringVar(value="2026-03-05")
    return_end_var = tk.StringVar(value="2026-03-05")
    min_stay_var = tk.StringVar(value="1")
    max_results_var = tk.StringVar(value="5")
    api_call_limit_var = tk.StringVar(value="0")
    nearby_origins_var = tk.StringVar(value="")
    nearby_dest_var = tk.StringVar(value="")
    min_layover_var = tk.StringVar(value="90")
    max_layover_var = tk.StringVar(value="360")
    provider_var = tk.StringVar(value="amadeus")
    data_var = tk.StringVar(value="data/sample_flights.json")
    api_base_var = tk.StringVar(value="")
    one_way_endpoint_var = tk.StringVar(value="/one-way")
    round_trip_endpoint_var = tk.StringVar(value="/round-trip")
    adults_var = tk.StringVar(value="1")
    cabin_var = tk.StringVar(value="ECONOMY")
    currency_var = tk.StringVar(value="USD")
    rate_limit_var = tk.StringVar(value="0.5")
    token_cache_var = tk.StringVar(value=".amadeus_token_cache.json")
    amadeus_credentials_var = tk.StringVar(value=".amadeus_credentials.json")
    rapidapi_credentials_var = tk.StringVar(value=".rapidapi_credentials.json")
    rapidapi_host_var = tk.StringVar(value="flights-sky.p.rapidapi.com")
    rapidapi_market_var = tk.StringVar(value="US")
    rapidapi_locale_var = tk.StringVar(value="en-US")
    rapidapi_details_var = tk.BooleanVar(value=False)
    provider_help_var = tk.StringVar(value="")
    origin_suggestions_var = tk.StringVar(value="")
    dest_suggestions_var = tk.StringVar(value="")

    def append_log(message: str) -> None:
        status_var.set(message)
        log_box.insert(tk.END, message + "\n")
        log_box.see(tk.END)
        root.update_idletasks()

    def set_busy(is_busy: bool) -> None:
        root.config(cursor="watch" if is_busy else "")
        next_btn.configure(state="disabled" if is_busy else "normal")
        back_btn.configure(state="disabled" if is_busy or step_index["value"] == 0 else "normal")

    def run_search() -> None:
        try:
            append_log("Starting search...")
            config = SearchConfig(
                origin=origin_var.get().strip().upper(),
                destination=dest_var.get().strip().upper(),
                depart_start=depart_start_var.get().strip(),
                depart_end=depart_end_var.get().strip(),
                return_start=return_start_var.get().strip(),
                return_end=return_end_var.get().strip(),
                min_stay=int(min_stay_var.get().strip() or "1"),
                max_results=int(max_results_var.get().strip() or "5"),
                nearby_origins=nearby_origins_var.get().strip().upper(),
                nearby_destinations=nearby_dest_var.get().strip().upper(),
                min_layover=int(min_layover_var.get().strip() or "90"),
                max_layover=int(max_layover_var.get().strip() or "360"),
                provider=provider_var.get(),
                data=data_var.get().strip(),
                api_base=api_base_var.get().strip(),
                one_way_endpoint=one_way_endpoint_var.get().strip(),
                round_trip_endpoint=round_trip_endpoint_var.get().strip(),
                adults=int(adults_var.get().strip() or "1"),
                cabin=cabin_var.get(),
                currency=currency_var.get().strip().upper(),
                rate_limit_s=float(rate_limit_var.get().strip() or "0.5"),
                token_cache=token_cache_var.get().strip(),
                amadeus_credentials=amadeus_credentials_var.get().strip(),
                rapidapi_credentials=rapidapi_credentials_var.get().strip(),
                rapidapi_host=rapidapi_host_var.get().strip(),
                rapidapi_market=rapidapi_market_var.get().strip(),
                rapidapi_locale=rapidapi_locale_var.get().strip(),
                rapidapi_fetch_details=bool(rapidapi_details_var.get()),
                api_call_limit_per_provider=int(api_call_limit_var.get().strip() or "0"),
            )
        except Exception as exc:
            append_log(f"Input error: {exc}")
            messagebox.showerror("Invalid input", str(exc))
            return

        try:
            set_busy(True)
            append_log(f"Provider: {config.provider}. Querying API...")
            append_log(
                "Route: "
                f"{config.origin}->{config.destination} | "
                f"Depart {config.depart_start}..{config.depart_end} | "
                f"Return {config.return_start}..{config.return_end}"
            )
            append_log(
                "Options: "
                f"adults={config.adults}, cabin={config.cabin}, currency={config.currency}, "
                f"min_stay={config.min_stay}, max_results={config.max_results}"
            )
            append_log(
                "API limit per provider: "
                f"{config.api_call_limit_per_provider or 'unlimited'}"
            )
            append_log(
                "Nearby: "
                f"origins={config.nearby_origins or 'none'} | "
                f"destinations={config.nearby_destinations or 'none'}"
            )
            append_log(
                "Connections: "
                f"min_layover={config.min_layover} min, max_layover={config.max_layover} min"
            )
            if config.provider == "amadeus":
                append_log(
                    "Amadeus: OAuth enabled, token cache "
                    f"{config.token_cache}, credentials file {config.amadeus_credentials}"
                )
            elif config.provider == "rest":
                append_log(
                    "REST: base "
                    f"{config.api_base}, one-way {config.one_way_endpoint}, "
                    f"round-trip {config.round_trip_endpoint}"
                )
            elif config.provider == "flights_sky":
                append_log(
                    "Flights-Sky (RapidAPI): host "
                    f"{config.rapidapi_host}, market {config.rapidapi_market}, "
                    f"locale {config.rapidapi_locale}"
                )
                append_log("Flights-Sky: polling for complete results if needed...")
                append_log(
                    "Flights-Sky: details "
                    + ("enabled (slower)" if config.rapidapi_fetch_details else "disabled")
                )
            else:
                append_log(f"Mock data: {config.data}")
            _, best = search_flights(config)
        except Exception as exc:
            append_log(f"Search error: {exc}")
            messagebox.showerror("Search error", str(exc))
            return
        finally:
            set_busy(False)

        results_box.delete("1.0", tk.END)
        if not best:
            append_log("No results found.")
            results_box.insert(tk.END, "No results found.\n")
            return
        results_box.insert(
            tk.END,
            "Total Price (all travelers) | Type | Provider | Duration | Stops | Route | Notes\n",
        )
        results_box.insert(
            tk.END,
            "-" * 120 + "\n",
        )
        for itin in best:
            results_box.insert(tk.END, format_itinerary(itin) + "\n")
        append_log(f"Search complete. Found {len(best)} results.")

    def update_provider_help(*_args: object) -> None:
        provider = provider_var.get()
        if provider == "amadeus":
            text = (
                "Amadeus (recommended): real-time shopping API. Requires key/secret. "
                "Uses OAuth + caching."
            )
        elif provider == "rest":
            text = "REST: connect any custom API that matches the offer schema."
        elif provider == "flights_sky":
            text = "Flights-Sky (RapidAPI): Skyscanner-like search. Requires RapidAPI key."
        else:
            text = "Mock: local JSON data, great for testing."
        provider_help_var.set(text)
        update_provider_fields()

    def update_provider_fields() -> None:
        provider = provider_var.get()
        for frame in (mock_frame, rest_frame, amadeus_frame, flights_sky_frame):
            frame.grid_remove()
        if provider == "mock":
            mock_frame.grid(row=0, column=0, sticky="we")
        elif provider == "rest":
            rest_frame.grid(row=0, column=0, sticky="we")
        elif provider == "amadeus":
            amadeus_frame.grid(row=0, column=0, sticky="we")
        elif provider == "flights_sky":
            flights_sky_frame.grid(row=0, column=0, sticky="we")

    def set_entry_state(widget: tk.Widget, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        try:
            widget.configure(state=state)
        except Exception:
            pass

    def update_flow_state(*_args: object) -> None:
        origin = origin_var.get().strip().upper()
        dest = dest_var.get().strip().upper()
        ready = origin in AIRPORT_INDEX and dest in AIRPORT_INDEX
        if ready:
            suggest_nearby()
        else:
            nearby_origins_var.set("")
            nearby_dest_var.set("")
            origin_suggestions_var.set("Enter valid airport codes to suggest nearby airports.")
            dest_suggestions_var.set("")

    def suggest_nearby() -> None:
        origin = origin_var.get().strip().upper()
        dest = dest_var.get().strip().upper()
        origin_near = suggest_nearby_airports(origin, limit=5, max_miles=250)
        dest_near = suggest_nearby_airports(dest, limit=5, max_miles=250)

        origin_suggestions_var.set(
            "Nearby origin airports: " + ", ".join(a for a, _ in origin_near)
            if origin_near
            else "No nearby origin airports found."
        )
        dest_suggestions_var.set(
            "Nearby destination airports: " + ", ".join(a for a, _ in dest_near)
            if dest_near
            else "No nearby destination airports found."
        )

        nearby_origins_var.set(",".join(a for a, _ in origin_near))
        nearby_dest_var.set(",".join(a for a, _ in dest_near))

    # Wizard steps
    steps_container = ttk.Frame(form)
    steps_container.pack(fill=tk.X)

    def date_widget(parent: ttk.Frame, var: tk.StringVar) -> tk.Widget:
        if DateEntry:
            return DateEntry(parent, textvariable=var, date_pattern="y-mm-dd")
        return ttk.Entry(parent, textvariable=var)

    step_frames: list[ttk.Frame] = []

    # Step 1: Route
    step1 = ttk.Frame(steps_container)
    step_frames.append(step1)
    add_row(step1, 0, "From (airport code, e.g., SFO)", ttk.Entry(step1, textvariable=origin_var))
    add_row(step1, 1, "To (airport code, e.g., LAX)", ttk.Entry(step1, textvariable=dest_var))
    ttk.Label(step1, text="Airport code = 3-letter IATA code used on tickets.").grid(
        row=2, column=1, sticky="w", padx=4, pady=2
    )
    origin_hint = ttk.Label(step1, textvariable=origin_suggestions_var)
    origin_hint.grid(row=3, column=1, sticky="w", padx=4, pady=2)
    dest_hint = ttk.Label(step1, textvariable=dest_suggestions_var)
    dest_hint.grid(row=4, column=1, sticky="w", padx=4, pady=2)
    step1.columnconfigure(1, weight=1)

    # Step 2: Dates
    step2 = ttk.Frame(steps_container)
    step_frames.append(step2)
    add_row(step2, 0, "Depart Start", date_widget(step2, depart_start_var))
    add_row(step2, 1, "Depart End", date_widget(step2, depart_end_var))
    add_row(step2, 2, "Return Start", date_widget(step2, return_start_var))
    add_row(step2, 3, "Return End", date_widget(step2, return_end_var))
    ttk.Label(step2, text="Pick a range for flexible dates.").grid(
        row=4, column=1, sticky="w", padx=4, pady=2
    )
    step2.columnconfigure(1, weight=1)

    # Step 3: Travelers and options
    step3 = ttk.Frame(steps_container)
    step_frames.append(step3)
    add_row(step3, 0, "Adults", ttk.Entry(step3, textvariable=adults_var))
    add_row(
        step3,
        1,
        "Cabin class",
        ttk.Combobox(
            step3,
            textvariable=cabin_var,
            values=["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"],
            state="readonly",
        ),
    )
    add_row(step3, 2, "Currency", ttk.Entry(step3, textvariable=currency_var))
    add_row(step3, 3, "Minimum stay (days)", ttk.Entry(step3, textvariable=min_stay_var))
    add_row(step3, 4, "Max results", ttk.Entry(step3, textvariable=max_results_var))
    add_row(
        step3,
        5,
        "API call limit per provider (0=unlimited)",
        ttk.Entry(step3, textvariable=api_call_limit_var),
    )
    ttk.Label(step3, text="Cabin class = seating level (Economy, Business, etc).").grid(
        row=6, column=1, sticky="w", padx=4, pady=2
    )
    step3.columnconfigure(1, weight=1)

    # Step 4: Nearby airports + connections
    step4 = ttk.Frame(steps_container)
    step_frames.append(step4)
    add_row(
        step4,
        0,
        "Nearby origin airports (comma-separated)",
        ttk.Entry(step4, textvariable=nearby_origins_var),
    )
    add_row(
        step4,
        1,
        "Nearby destination airports (comma-separated)",
        ttk.Entry(step4, textvariable=nearby_dest_var),
    )
    add_row(step4, 2, "Min connection time (min)", ttk.Entry(step4, textvariable=min_layover_var))
    add_row(step4, 3, "Max connection time (min)", ttk.Entry(step4, textvariable=max_layover_var))
    ttk.Label(
        step4,
        text="Connection time = time between flights for self-transfer itineraries.",
    ).grid(row=4, column=1, sticky="w", padx=4, pady=2)
    step4.columnconfigure(1, weight=1)

    # Step 5: Provider
    step5 = ttk.Frame(steps_container)
    step_frames.append(step5)
    provider_frame = ttk.Frame(step5)
    provider_combo = ttk.Combobox(
        provider_frame,
        textvariable=provider_var,
        values=["amadeus", "flights_sky", "rest", "mock"],
        state="readonly",
    )
    provider_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)
    add_row(step5, 0, "Provider", provider_frame)

    provider_help = ttk.Label(step5, textvariable=provider_help_var, wraplength=720)
    provider_help.grid(row=1, column=1, sticky="w", padx=4, pady=2)

    provider_detail_container = ttk.Frame(step5)
    provider_detail_container.grid(row=2, column=1, sticky="we", padx=4, pady=2)
    provider_detail_container.columnconfigure(0, weight=1)

    mock_frame = ttk.Frame(provider_detail_container)
    ttk.Label(mock_frame, text="Mock Data Path").grid(
        row=0, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(mock_frame, textvariable=data_var).grid(
        row=0, column=1, sticky="we", padx=4, pady=2
    )
    mock_frame.columnconfigure(1, weight=1)

    rest_frame = ttk.Frame(provider_detail_container)
    ttk.Label(rest_frame, text="REST API Base").grid(
        row=0, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(rest_frame, textvariable=api_base_var).grid(
        row=0, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(rest_frame, text="REST One-Way Endpoint").grid(
        row=1, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(rest_frame, textvariable=one_way_endpoint_var).grid(
        row=1, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(rest_frame, text="REST Round-Trip Endpoint").grid(
        row=2, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(rest_frame, textvariable=round_trip_endpoint_var).grid(
        row=2, column=1, sticky="we", padx=4, pady=2
    )
    rest_frame.columnconfigure(1, weight=1)

    amadeus_frame = ttk.Frame(provider_detail_container)
    ttk.Label(amadeus_frame, text="Adults").grid(
        row=0, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(amadeus_frame, textvariable=adults_var).grid(
        row=0, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(amadeus_frame, text="Cabin").grid(
        row=1, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Combobox(
        amadeus_frame,
        textvariable=cabin_var,
        values=["ECONOMY", "PREMIUM_ECONOMY", "BUSINESS", "FIRST"],
        state="readonly",
    ).grid(row=1, column=1, sticky="we", padx=4, pady=2)
    ttk.Label(amadeus_frame, text="Currency").grid(
        row=2, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(amadeus_frame, textvariable=currency_var).grid(
        row=2, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(amadeus_frame, text="Rate Limit (s)").grid(
        row=3, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(amadeus_frame, textvariable=rate_limit_var).grid(
        row=3, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(amadeus_frame, text="Token Cache Path").grid(
        row=4, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(amadeus_frame, textvariable=token_cache_var).grid(
        row=4, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(amadeus_frame, text="Amadeus Credentials JSON").grid(
        row=5, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(amadeus_frame, textvariable=amadeus_credentials_var).grid(
        row=5, column=1, sticky="we", padx=4, pady=2
    )
    amadeus_frame.columnconfigure(1, weight=1)

    flights_sky_frame = ttk.Frame(provider_detail_container)
    ttk.Label(flights_sky_frame, text="RapidAPI Credentials JSON").grid(
        row=0, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(flights_sky_frame, textvariable=rapidapi_credentials_var).grid(
        row=0, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(flights_sky_frame, text="RapidAPI Host").grid(
        row=1, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(flights_sky_frame, textvariable=rapidapi_host_var).grid(
        row=1, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(flights_sky_frame, text="Market").grid(
        row=2, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(flights_sky_frame, textvariable=rapidapi_market_var).grid(
        row=2, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Label(flights_sky_frame, text="Locale").grid(
        row=3, column=0, sticky="w", padx=4, pady=2
    )
    ttk.Entry(flights_sky_frame, textvariable=rapidapi_locale_var).grid(
        row=3, column=1, sticky="we", padx=4, pady=2
    )
    ttk.Checkbutton(
        flights_sky_frame,
        text="Fetch per-itinerary details (slower)",
        variable=rapidapi_details_var,
    ).grid(row=4, column=1, sticky="w", padx=4, pady=2)
    flights_sky_frame.columnconfigure(1, weight=1)

    form.columnconfigure(1, weight=1)

    # Wizard navigation
    step_index = {"value": 0}

    def show_step(index: int) -> None:
        step_index["value"] = index
        for i, frame in enumerate(step_frames):
            frame.pack_forget()
            if i == index:
                frame.pack(fill=tk.X)
        back_btn.configure(state="normal" if index > 0 else "disabled")
        next_btn.configure(text="Search" if index == len(step_frames) - 1 else "Next")

    def validate_step(index: int) -> bool:
        if index == 0:
            origin = origin_var.get().strip().upper()
            dest = dest_var.get().strip().upper()
            if origin not in AIRPORT_INDEX or dest not in AIRPORT_INDEX:
                messagebox.showerror(
                    "Invalid airports",
                    "Please enter valid 3-letter airport codes (IATA).",
                )
                return False
        return True

    def next_step() -> None:
        idx = step_index["value"]
        if not validate_step(idx):
            return
        if idx == len(step_frames) - 1:
            run_search()
            return
        show_step(idx + 1)

    def prev_step() -> None:
        idx = step_index["value"]
        if idx > 0:
            show_step(idx - 1)

    button_row = ttk.Frame(main)
    button_row.pack(fill=tk.X, pady=8)
    back_btn = ttk.Button(button_row, text="Back", command=prev_step)
    back_btn.pack(side=tk.LEFT)
    next_btn = ttk.Button(button_row, text="Next", command=next_step)
    next_btn.pack(side=tk.LEFT, padx=6)

    status_var = tk.StringVar(value="Ready.")
    status_line = ttk.Label(main, textvariable=status_var)
    status_line.pack(fill=tk.X, pady=(0, 4))

    results_box = tk.Text(main, height=18, font="TkFixedFont")
    results_box.pack(fill=tk.BOTH, expand=True)

    log_box = tk.Text(main, height=6)
    log_box.pack(fill=tk.BOTH, expand=False)

    hint_lines = []
    if DateEntry is None:
        hint_lines.append("Install tkcalendar for date picker: pip install tkcalendar")
    hint_lines.append(
        "Amadeus requires AMADEUS_API_KEY / AMADEUS_API_SECRET env vars or a credentials file."
    )
    hint_lines.append("REST provider uses TRAVEL_API_KEY.")
    hint = ttk.Label(main, text=" ".join(hint_lines))
    hint.pack(fill=tk.X, pady=4)

    provider_var.trace_add("write", update_provider_help)
    origin_var.trace_add("write", update_flow_state)
    dest_var.trace_add("write", update_flow_state)

    update_provider_help()
    update_flow_state()
    show_step(0)

    return root


def main() -> None:
    root = build_app()
    root.mainloop()


if __name__ == "__main__":
    main()
