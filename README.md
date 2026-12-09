# Fuel Route Optimizer API

A Django REST API that returns an OSRM driving route as GeoJSON and an estimated minimum-cost refuelling plan using the supplied station-price CSV.

## Requirements

- Python 3.12 or newer (Python 3.14 is supported by the pinned Django/DRF releases)
- Internet access to the public Nominatim geocoder and OSRM demo router, or compatible self-hosted endpoints
- The supplied `data/fuel-prices-for-be-assessment.csv`

The API uses Django 6.1.4, the latest stable release as of December 9, 2026, and Django REST Framework 3.18.3. [Django releases on PyPI](https://pypi.org/project/Django/) · [DRF on PyPI](https://pypi.org/project/djangorestframework/)

## Quick start

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:GEOCODER_USER_AGENT = "FuelRouteOptimizer/1.0 (your-contact-email@example.com)"
```

The supplied CSV and its prepared coordinate subset are included under `data/`. The API is ready to use. To regenerate the coordinates from the original CSV, run:

```powershell
python manage.py geocode_stations
```

The command filters US states, deduplicates station identity rows, then submits batches of 1,000 to the free US Census Geocoder and writes matched coordinates to `data/stations_geocoded.csv`. Non-US provinces in the source CSV are skipped. The Census endpoint accepts up to 10,000 records per batch. [Census batch geocoder documentation](https://geocoding.geo.census.gov/geocoder/Geocoding_Services_API.html)

Then start the server:

```powershell
python manage.py runserver
```

For production, set a secret `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG=false`, a real contact in `GEOCODER_USER_AGENT`, and run:

```bash
gunicorn config.wsgi:application
```

The public Nominatim server requires an identifying User-Agent, caching, and no more than one request per second. This app caches successful location lookups for 30 days. The public OSRM demo server is intended for limited-use demos, not an SLA-backed production service; configure a hosted or self-operated endpoint for production volume. [Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/) · [OSRM route API](https://project-osrm.org/docs/v26.5.0/http)

## API

### `GET /health/`

Returns `{"status":"ok"}`.

### `POST /api/v1/route/`

Request:

```json
{
  "start": "New York, NY",
  "finish": "Washington, DC"
}
```

Response includes route distance and duration, full GeoJSON `LineString` geometry (coordinates are `[longitude, latitude]`), fuel use, an estimated departure fill, and selected route stops with prices and costs. Example shape:

```json
{
  "route": {
    "start": "New York, NY, United States",
    "finish": "Washington, DC, United States",
    "distance_miles": 225.1,
    "duration_seconds": 14300,
    "geometry": {"type": "LineString", "coordinates": [[-74.0, 40.7], [-77.0, 38.9]]},
    "geometry_format": "GeoJSON LineString (longitude, latitude)"
  },
  "vehicle": {"maximum_range_miles": 500.0, "efficiency_miles_per_gallon": 10.0},
  "fuel": {
    "total_gallons": 22.51,
    "total_cost": 75.0,
    "currency": "USD",
    "initial_fuel_estimate": {"assumption": "...", "price_per_gallon": 3.3, "gallons": 22.51, "estimated_cost": 74.28},
    "stops": []
  },
  "data_notes": {"eligible_route_stations": 12, "maximum_station_detour_miles": 20.0, "price_basis": "..."}
}
```

The route request performs up to two Nominatim lookups (usually cache hits after first use) and one OSRM route request. Uncached public Nominatim requests are spaced at least one second apart to honor its usage policy. Stop selection is local. A stop is considered when it is at most 20 miles from the route. HTTP 400 indicates invalid/unmatched locations; 422 indicates an unsupported or infeasible route; 503 indicates provider or station-data setup failures. Anonymous requests are throttled at 60/hour by default.

## Fuel model and limitations

- Vehicle consumption is fixed at 10 mpg and the maximum leg is 500 miles.
- The optimizer solves a minimum-cost path over stations projected onto the route, with fuel bought to cover the next leg. Stations farther than 20 miles from the route are omitted.
- Since the assignment does not provide starting tank level or fuel price at departure, departure fuel cost is estimated using the lowest listed price among route stations reachable within the first 500 miles. The response reports this assumption separately. This provides a full-trip fuel-cost estimate rather than treating the initial tank as free.
- Dataset prices are used as provided, interpreted as USD per gallon. The input has 8,151 complete records; it includes Canadian provinces, which are excluded. It contains no coordinates and repeat station/location rows exist. Census matched 543 of 6,855 unique US station rows; many highway exit descriptions are not full street addresses. Only matched points are used, so routes through sparse areas can report infeasible station coverage. Improve coverage by supplying verified coordinates for unmatched stations.
- Public geocoding/routing endpoints can change availability and are not production SLAs. For production traffic, use a supported routing/geocoding host and honor its terms.

## Tests

```powershell
python manage.py test
```

The test suite covers distance projection, range feasibility, cost selection, input validation, response geometry, and the provider call count with mocked external services. Run it after dependency installation; no external API access is required for tests.

## GitHub submission

Create a public or interviewer-accessible GitHub repository, add the contents of this directory, and push the default branch. The dataset is included; generated geocodes, secrets, and local database are excluded. Add a concise repository description such as “Django API for US driving routes and cost-aware fuel stops.” Do not commit `.env` or any private credentials.

