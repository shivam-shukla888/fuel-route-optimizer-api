import math

def haversine_miles(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 3958.7613 * 2 * math.asin(math.sqrt(h))

def project_onto_route(point, coordinates):
    """Return (along-route miles, off-route miles) using local equirectangular segments."""
    cumulative = 0.0
    best = (0.0, float("inf"))
    for left, right in zip(coordinates, coordinates[1:]):
        segment = haversine_miles(left, right)
        if segment == 0:
            continue
        lat0 = math.radians((left[0] + right[0] + point[0]) / 3)
        scale_x, scale_y = math.cos(lat0), 1.0
        ax, ay = left[1] * scale_x, left[0] * scale_y
        bx, by = right[1] * scale_x, right[0] * scale_y
        px, py = point[1] * scale_x, point[0] * scale_y
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1)))
        nearest = (ay + t * dy, (ax + t * dx) / scale_x)
        offset = haversine_miles(point, nearest)
        along = cumulative + t * segment
        if offset < best[1]:
            best = (along, offset)
        cumulative += segment
    return best

