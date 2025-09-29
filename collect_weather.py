from dotenv import load_dotenv
load_dotenv()

import os
import sys
import time
from typing import Dict, List, Tuple

import requests

import firebase_admin
from firebase_admin import credentials, db

WEATHERAPI_KEY = os.getenv('WEATHERAPI_KEY')
WEATHERAPI_BASE = "https://api.weatherapi.com/v1/forecast.json"

FIREBASE_SERVICE_ACCOUNT = os.getenv('SERVICE_ACCOUNT_PATH')
FIREBASE_DB_URL = os.getenv('FIREBASE_DB_URL')


FORECAST_DAYS = 3
REQUEST_TIMEOUT = 30



def init_firebase() -> None:
    if not firebase_admin._apps:
        cred = credentials.Certificate(FIREBASE_SERVICE_ACCOUNT)
        firebase_admin.initialize_app(cred, {"databaseURL": FIREBASE_DB_URL})


def fetch_weather(lat: float, lon: float) -> Dict:
    if not WEATHERAPI_KEY or WEATHERAPI_KEY.startswith("REPLACE_"):
        raise RuntimeError("Nedostaje WEATHERAPI_KEY (postavi env var ili unesi ključ).")

    params = {
        "key": WEATHERAPI_KEY,
        "q": f"{lat},{lon}",
        "days": FORECAST_DAYS,
        "aqi": "no",
        "alerts": "no",
    }
    resp = requests.get(WEATHERAPI_BASE, params=params, timeout=REQUEST_TIMEOUT)
    try:
        resp.raise_for_status()
    except requests.HTTPError:
        print(f"[HTTP {resp.status_code}] {resp.text}", file=sys.stderr)
        raise
    return resp.json()


def transform(data: Dict) -> Tuple[Dict, List, List, Dict]:
    location = data.get("location", {}) or {}
    current = data.get("current", {}) or {}

    forecast = data.get("forecast", {}) or {}
    days: List[Dict] = forecast.get("forecastday", []) or []

    hourly: List[Dict] = []
    for d in days:
        hourly.extend(d.get("hour", []) or [])

    daily: List[Dict] = []
    for d in days:
        day_payload = d.get("day", {}) or {}
        daily.append({
            "date": d.get("date"),
            **day_payload
        })

    meta = {
        "lat": location.get("lat"),
        "lon": location.get("lon"),
        "name": location.get("name"),
        "region": location.get("region"),
        "country": location.get("country"),
        "tz_id": location.get("tz_id"),
        "localtime": location.get("localtime"),
        "provider": "weatherapi.com",
        "fetched_at_utc": int(time.time())
    }

    return current, hourly, daily, meta


def save_to_firebase(city: str, current: Dict, hourly: List, daily: List, meta: Dict) -> None:
    ref = db.reference(f"weather/{city}")
    payload = {
        "current": current,
        "hourly": hourly,
        "daily": daily,
        "meta": meta
    }
    ref.set(payload)


def upsert_city(city: str, lat: float, lon: float) -> None:
    raw = fetch_weather(lat, lon)
    current, hourly, daily, meta = transform(raw)
    save_to_firebase(city, current, hourly, daily, meta)
    print(f"✅ {city}: upisano {len(hourly)} hourly i {len(daily)} daily zapisa.")


if __name__ == "__main__":
    init_firebase()


    cities = [
        ("sarajevo", 43.8563, 18.4131),
        # ("mostar", 43.3438, 17.8078),
        # ("banjaluka", 44.7722, 17.1910),
    ]
    for name, la, lo in cities:
        upsert_city(name, la, lo)

    print("Sve gotovo.")
