from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response
from rest_framework import status

from .serializers import RouteRequestSerializer
from .services.geo import haversine_miles, project_onto_route
from .services.optimizer import Candidate, choose_stops
from .services.providers import ProviderError, geocode_us, get_route, load_stations

MAX_RANGE_MILES = 500.0
MPG = 10.0
MAX_STATION_DETOUR_MILES = 20.0

@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})

@api_view(["POST"])
def optimize_route(request):
    serializer = RouteRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        start = geocode_us(serializer.validated_data["start"])
        finish = geocode_us(serializer.validated_data["finish"])
        route = get_route(start, finish)
        if route["distance_miles"] > 5000:
            return Response({"detail": "Routes over 5,000 miles are not supported."}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        stations = load_stations()
        candidates = []
        coords = route["coordinates_lat_lon"]
        min_lat, max_lat = min(p[0] for p in coords) - 0.35, max(p[0] for p in coords) + 0.35
        min_lon, max_lon = min(p[1] for p in coords) - 0.55, max(p[1] for p in coords) + 0.55
        for station in stations:
            if not (min_lat <= station["lat"] <= max_lat and min_lon <= station["lon"] <= max_lon):
                continue
            along, detour = project_onto_route((station["lat"], station["lon"]), coords)
            if detour <= MAX_STATION_DETOUR_MILES and 0 < along < route["distance_miles"]:
                candidates.append(Candidate(along, station["price"], station))
        plan = choose_stops(candidates, route["distance_miles"], MAX_RANGE_MILES, MPG)
        if plan is None:
            return Response({"detail": "No feasible fuel-stop plan found. The route may exceed the available station coverage."},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except ProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    miles = route["distance_miles"]
    gallons = miles / MPG
    return Response({
        "route": {"start": start["label"], "finish": finish["label"], "distance_miles": round(miles, 2),
                  "duration_seconds": round(route["duration_seconds"]), "geometry": route["geometry"],
                  "geometry_format": "GeoJSON LineString (longitude, latitude)"},
        "vehicle": {"maximum_range_miles": MAX_RANGE_MILES, "efficiency_miles_per_gallon": MPG},
        "fuel": {"total_gallons": round(gallons, 3), "total_cost": plan["total_cost"],
                 "currency": "USD", "initial_fuel_estimate": plan["initial_fuel"], "stops": plan["stops"]},
        "data_notes": {"eligible_route_stations": len(candidates), "maximum_station_detour_miles": MAX_STATION_DETOUR_MILES,
                       "price_basis": "provided CSV retail price; prices are treated as USD per US gallon"}
    })

