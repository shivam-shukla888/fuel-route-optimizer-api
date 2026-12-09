# Postman and Loom demo (under 5 minutes)

## Postman

1. Run the server and verify `GET http://127.0.0.1:8000/health/` returns `200`.
2. Create `POST http://127.0.0.1:8000/api/v1/route/` with header `Content-Type: application/json` and body:

   ```json
   {"start":"New York, NY","finish":"Washington, DC"}
   ```

3. Show the route distance, GeoJSON LineString, calculated gallons/cost, and selected stops. Mention the documented departure-fuel assumption.
4. Optionally demonstrate validation with an identical start and finish, then a longer route to show multiple fuel stops.

## Loom outline (about 3 minutes)

- **0:00–0:25** State the input and output goal.
- **0:25–1:20** Send the Postman request and point out map-ready GeoJSON and fuel totals.
- **1:20–2:20** Briefly show `optimizer.py` (range-constrained minimum-cost path) and `geocode_stations.py` (one-time batch prep).
- **2:20–2:50** Show tests and mention the one route call plus cached endpoint lookup behavior.
- **2:50–3:00** Close with the repository location.

The GitHub repository URL and Loom recording must be created in the user's accounts and then attached to the hiring conversation. No upload or publication has been performed by this project setup.

