from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    distance_miles: float
    price_per_gallon: float
    station: dict

def choose_stops(candidates, route_miles, max_range_miles=500.0, mpg=10.0):
    """Minimum-cost path in a range-constrained DAG; departure fuel is priced at cheapest reachable listed stop."""
    reachable = [c for c in candidates if c.distance_miles <= max_range_miles]
    if not reachable:
        return None
    departure_price = min(c.price_per_gallon for c in reachable)
    nodes = [Candidate(0.0, departure_price, {"name": "Departure fuel estimate", "kind": "initial_fuel"})]
    nodes += sorted((c for c in candidates if 0 < c.distance_miles < route_miles), key=lambda c: c.distance_miles)
    nodes.append(Candidate(route_miles, 0.0, {"name": "Finish", "kind": "finish"}))
    n = len(nodes)
    costs = [float("inf")] * n
    previous = [None] * n
    costs[0] = 0.0
    for j in range(1, n):
        for i in range(j):
            leg = nodes[j].distance_miles - nodes[i].distance_miles
            if leg <= max_range_miles + 1e-8 and costs[i] < float("inf"):
                # Fuel for the segment is priced at its departure point. The departure
                # point uses the cheapest available route stop within one tank's range.
                price = nodes[i].price_per_gallon
                value = costs[i] + (leg / mpg) * price
                if value < costs[j]:
                    costs[j], previous[j] = value, i
    if previous[-1] is None:
        return None
    path, index = [], n - 1
    while index is not None:
        path.append(index)
        index = previous[index]
    path.reverse()
    first_leg = nodes[path[1]].distance_miles - nodes[0].distance_miles
    initial = {"assumption": "Departure fuel priced at the cheapest listed stop reachable within 500 route miles.",
               "price_per_gallon": round(departure_price, 3), "gallons": round(first_leg / mpg, 3),
               "estimated_cost": round(first_leg / mpg * departure_price, 2)}
    selected = []
    for current, nxt in zip(path, path[1:]):
        node = nodes[current]
        if current != 0:
            gallons = (nodes[nxt].distance_miles - node.distance_miles) / mpg
            selected.append({**node.station, "route_distance_miles": round(node.distance_miles, 2),
                             "gallons_purchased": round(gallons, 3), "price_per_gallon": round(node.price_per_gallon, 3),
                             "estimated_cost": round(gallons * node.price_per_gallon, 2)})
    return {"stops": selected, "initial_fuel": initial, "total_cost": round(costs[-1], 2)}

