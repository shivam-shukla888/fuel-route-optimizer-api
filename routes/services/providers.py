import csv
import os
import time
import threading
from pathlib import Path

import requests
from django.core.cache import cache

USER_AGENT = os.getenv("GEOCODER_USER_AGENT", "FuelRouteAssessment/1.0 (contact: configure GEOCODER_USER_AGENT)")
GEOCODER_URL = os.getenv("GEOCODER_URL", "https://nominatim.openstreetmap.org/search")
OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org/route/v1/driving")
STATIONS_FILE = Path(os.getenv("STATIONS_FILE", Path(__file__).resolve().parents[2] / "data" / "stations_geocoded.csv"))
_GEOCODER_LOCK = threading.Lock()
_LAST_GEOCODER_CALL = 0.0

class ProviderError(Exception):
    pass

def geocode_us(place):
    global _LAST_GEOCODER_CALL
    key = "fuelroute:geocode:" + place.casefold()
    result = cache.get(key)
    if result:
        return result
    # Respect the public Nominatim limit on the uncached demo deployment.
    with _GEOCODER_LOCK:
        delay = 1.0 - (time.monotonic() - _LAST_GEOCODER_CALL)
        if delay > 0:
            time.sleep(delay)
        try:
            response = requests.get(GEOCODER_URL, params={"q": place, "format": "jsonv2", "countrycodes": "us", "limit": 1},
                                    headers={"User-Agent": USER_AGENT}, timeout=8)
            response.raise_for_status()
            matches = response.json()
        except requests.RequestException as exc:
            raise ProviderError("Location search is temporarily unavailable.") from exc
        finally:
            _LAST_GEOCODER_CALL = time.monotonic()
    if not matches:
        raise ValueError(f"Could not find a US location for '{place}'.")
    match = matches[0]
    result = {"lat": float(match["lat"]), "lon": float(match["lon"]), "label": match.get("display_name", place)}
    cache.set(key, result, 60 * 60 * 24 * 30)
    return result

def get_route(start, finish):
    url = f"{OSRM_URL}/{start['lon']},{start['lat']};{finish['lon']},{finish['lat']}"
    try:
        response = requests.get(url, params={"overview": "full", "geometries": "geojson", "steps": "false"}, timeout=15)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise ProviderError("Routing is temporarily unavailable.") from exc
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise ValueError("No driving route could be found between these locations.")
    route = payload["routes"][0]
    # OSRM GeoJSON points are [longitude, latitude]. Normalize to [latitude, longitude].
    coordinates = [[lat, lon] for lon, lat in route["geometry"]["coordinates"]]
    return {"distance_miles": route["distance"] / 1609.344, "duration_seconds": route["duration"],
            "geometry": {"type": "LineString", "coordinates": route["geometry"]["coordinates"]},
            "coordinates_lat_lon": coordinates}

def load_stations():
    if not STATIONS_FILE.exists():
        raise ProviderError("Fuel station coordinates are not installed. Run the documented Census geocoding setup command.")
    try:
        with STATIONS_FILE.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        return [{"name": r["Truckstop Name"], "city": r["City"], "state": r["State"], "address": r["Address"],
                 "lat": float(r["Latitude"]), "lon": float(r["Longitude"]), "price": float(r["Retail Price"]),
                 "truckstop_id": r["OPIS Truckstop ID"]} for r in rows]
    except (OSError, KeyError, ValueError, csv.Error) as exc:
        raise ProviderError("Fuel station coordinate data is invalid.") from exc

