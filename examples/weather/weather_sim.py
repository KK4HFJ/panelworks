"""
A pretend Open-Meteo, so the weather example runs offline and in tests.

    python -m panelworks --simulator weather            # listens on 127.0.0.1:5023

then start the panel with WEATHER_URL pointing at it:

    set WEATHER_URL=http://127.0.0.1:5023/v1/forecast          (Windows)
    export WEATHER_URL=http://127.0.0.1:5023/v1/forecast       (Linux / macOS)
    python -m panelworks --example weather --mcp none

It answers /v1/forecast with the same JSON shape as api.open-meteo.com for the
variables the example asks for, honors temperature_unit / wind_speed_unit /
precipitation_unit, and drifts: a cold front comes through every 6 minutes. The wind
picks up into the gauge's red zone (about 50 mph), gusts set off Gusts, it rains and
storms, and the cold air behind it drops below freezing (about 29 °F), which sets off
Freeze. Every request moves the weather on a little.

The panel shows two clocks: the chart's time axis is this PC's clock, while "as of",
sunrise and sunset are the forecast location's time (timezone=auto).
"""
import json
import math
import random
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 5023


class Weather:
    """The weather, in metric (°C, km/h, mm, hPa); converted per request."""

    def __init__(self):
        self.lock = threading.Lock()
        self.t0 = time.time()
        self.requests = 0
        self.override = {}                    # tests can force values: {"temperature_2m": -3}

    def now(self):
        """Current conditions: a front passes every 6 minutes."""
        p = ((time.time() - self.t0) / 360.0) % 1.0          # 0..1 through the front
        front = math.exp(-((p - 0.5) ** 2) / 0.02)           # 0 calm .. 1 in the front
        temp = 9.0 - 10.5 * p + random.uniform(-0.2, 0.2)     # 9 °C down to -1.5 °C (Freeze)
        wind = 8 + 72 * front + random.uniform(-2, 2)        # peak 80 km/h, 50 mph (red zone)
        code = 95 if front > 0.85 else 63 if front > 0.5 else 61 if front > 0.25 else 3 if p > 0.2 else 1
        cur = {
            "temperature_2m": round(temp, 1), "apparent_temperature": round(temp - wind / 12, 1),
            "relative_humidity_2m": int(55 + 40 * front), "precipitation": round(4.0 * front, 1),
            "weather_code": code, "wind_speed_10m": round(max(0.0, wind), 1),
            "wind_direction_10m": int(200 + 120 * p) % 360, "wind_gusts_10m": round(max(0.0, wind * 1.4), 1),
            "pressure_msl": round(1018 - 14 * front, 1),
        }
        cur.update(self.override)
        return cur


W = Weather()
C_TO_F = lambda c: c * 9 / 5 + 32  # noqa: E731
SPEED = {"kmh": 1.0, "mph": 0.621371, "ms": 1 / 3.6, "kn": 0.539957}


def forecast(query):
    q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    f_temp = q.get("temperature_unit") == "fahrenheit"
    sp = SPEED.get(q.get("wind_speed_unit", "kmh"), 1.0)
    inch = q.get("precipitation_unit") == "inch"
    with W.lock:
        W.requests += 1
        cur = W.now()
    t = lambda c: round(C_TO_F(c), 1) if f_temp else c  # noqa: E731
    current = {"time": time.strftime("%Y-%m-%dT%H:%M"), "interval": 900}
    for name in (q.get("current") or "").split(","):
        if name not in cur:
            continue
        v = cur[name]
        if name in ("temperature_2m", "apparent_temperature"):
            v = t(v)
        elif name.startswith("wind_speed") or name.startswith("wind_gusts"):
            v = round(v * sp, 1)
        elif name == "precipitation" and inch:
            v = round(v / 25.4, 2)
        current[name] = v
    today = time.strftime("%Y-%m-%d")
    daily_all = {"time": [today], "temperature_2m_max": [t(10.4)], "temperature_2m_min": [t(-1.5)],
                 "precipitation_probability_max": [80], "sunrise": [today + "T06:42"],
                 "sunset": [today + "T16:38"], "weather_code": [63]}
    daily = {k: daily_all[k] for k in ["time"] + (q.get("daily") or "").split(",") if k in daily_all}
    out = {"latitude": float(q.get("latitude", 36.16)), "longitude": float(q.get("longitude", -86.78)),
           "timezone": "America/Chicago", "elevation": 182.0,
           "current_units": {"temperature_2m": "°F" if f_temp else "°C"}, "current": current}
    if len(daily) > 1:
        out["daily"] = daily
    hourly = hourly_block(q, t, sp, inch)
    if hourly:
        out["hourly"] = hourly
        out["hourly_units"] = {"temperature_2m": "°F" if f_temp else "°C"}
    return out


def hourly_block(q, t, sp, inch):
    """Open-Meteo's hourly arrays, from this hour on: forecast_hours if given, else
    forecast_days x 24 (the API's default is 7 days). The day follows the daily block:
    coldest (-1.5 °C) about 03:00, warmest (10.4 °C) about 15:00, a shower mid-afternoon."""
    names = [n for n in (q.get("hourly") or "").split(",") if n]
    if not names:
        return None
    try:
        n = int(q["forecast_hours"]) if "forecast_hours" in q else int(q.get("forecast_days", 7)) * 24
    except ValueError:
        n = 24
    n = max(1, min(n, 384))
    start = int(time.time() // 3600 * 3600)
    out = {"time": [time.strftime("%Y-%m-%dT%H:00", time.localtime(start + h * 3600)) for h in range(n)]}
    for name in names:
        vals = []
        for h in range(n):
            hour = time.localtime(start + h * 3600).tm_hour
            day = math.cos((hour - 15) / 24 * 2 * math.pi)       # 1 at 15:00, -1 at 03:00
            shower = math.exp(-((hour - 16) ** 2) / 4.0)          # 0..1, peak 16:00
            temp = 4.45 + 5.95 * day
            v = {"temperature_2m": t(round(temp, 1)),
                 "apparent_temperature": t(round(temp - 2.0, 1)),
                 "relative_humidity_2m": int(80 - 20 * day + 15 * shower),
                 "precipitation_probability": int(10 + 70 * shower),
                 "precipitation": round(2.0 * shower / (25.4 if inch else 1), 2),
                 "weather_code": 63 if shower > 0.5 else 3,
                 "wind_speed_10m": round((10 + 15 * shower) * sp, 1),
                 "wind_gusts_10m": round((16 + 24 * shower) * sp, 1)}.get(name)
            if v is None:
                break                                        # unknown variable: leave it out
            vals.append(v)
        if len(vals) == n:
            out[name] = vals
    return out


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path.rstrip("/") != "/v1/forecast":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"error": true, "reason": "Not found"}')
            return
        body = json.dumps(forecast(u.query)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def serve(port=PORT):
    """Run the server (blocks). Returns nothing; stop it with Ctrl+C."""
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    print(f"Pretend Open-Meteo on http://127.0.0.1:{port}/v1/forecast  (Ctrl+C to stop)")
    print(f"Start the panel with WEATHER_URL=http://127.0.0.1:{port}/v1/forecast")
    serve(port)
