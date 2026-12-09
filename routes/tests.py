from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from .services.geo import haversine_miles, project_onto_route
from .services.optimizer import Candidate, choose_stops

class GeographyTests(SimpleTestCase):
    def test_haversine_known_distance(self):
        self.assertAlmostEqual(haversine_miles((40.7128, -74.006), (38.9072, -77.036)), 204.0, delta=2)

    def test_projects_station_near_route(self):
        along, off = project_onto_route((0.1, 0.5), [(0, 0), (0, 1)])
        self.assertAlmostEqual(along, 34.55, delta=0.3)
        self.assertAlmostEqual(off, 6.91, delta=0.3)

class OptimizerTests(SimpleTestCase):
    def test_chooses_cheaper_reachable_station(self):
        candidates = [Candidate(200, 5.0, {"name": "Expensive"}), Candidate(400, 2.0, {"name": "Cheap"})]
        result = choose_stops(candidates, 600, 500, 10)
        self.assertEqual([s["name"] for s in result["stops"]], ["Cheap"])
        self.assertEqual(result["initial_fuel"]["estimated_cost"], 80.0)
        self.assertEqual(result["total_cost"], 120.0)

    def test_reports_infeasible_gap(self):
        self.assertIsNone(choose_stops([], 501, 500, 10))

    def test_leg_never_exceeds_range(self):
        candidates = [Candidate(250, 3.0, {"name": "Midpoint"})]
        result = choose_stops(candidates, 750, 500, 10)
        self.assertEqual([s["name"] for s in result["stops"]], ["Midpoint"])

class RouteApiTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_valid_route_uses_two_geocodes_and_one_route_request(self):
        start = {"lat": 40.7, "lon": -74.0, "label": "New York, NY"}
        finish = {"lat": 38.9, "lon": -77.0, "label": "Washington, DC"}
        route = {"distance_miles": 225, "duration_seconds": 14000,
                 "geometry": {"type": "LineString", "coordinates": [[-74, 40.7], [-77, 38.9]]},
                 "coordinates_lat_lon": [(40.7, -74), (38.9, -77)]}
        with patch("routes.views.geocode_us", side_effect=[start, finish]) as geocode, \
             patch("routes.views.get_route", return_value=route) as route_call, \
             patch("routes.views.load_stations", return_value=[{"lat": 39.7, "lon": -75.5, "price": 3.0,
                 "name": "Test Stop", "city": "Test", "state": "PA", "address": "I-95", "truckstop_id": "1"}]):
            response = self.client.post("/api/v1/route/", {"start": "New York, NY", "finish": "Washington, DC"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(geocode.call_count, 2)
        route_call.assert_called_once()
        self.assertEqual(response.data["fuel"]["total_gallons"], 22.5)
        self.assertEqual(response.data["route"]["geometry"]["type"], "LineString")

    def test_invalid_input_is_rejected(self):
        response = self.client.post("/api/v1/route/", {"start": "Same", "finish": " same "}, format="json")
        self.assertEqual(response.status_code, 400)

