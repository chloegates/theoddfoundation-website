import json
import urllib.parse
import urllib.request

from stores import ATLANTA_BOUNDS, ATLANTA_LABEL, haversine_miles, is_in_atlanta_metro

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "OddFoundation/1.0 (food recovery app)"


def geocode_location(query):
    query = query.strip()
    if not query:
        return None

    if "atlanta" not in query.lower() and "georgia" not in query.lower():
        query = f"{query}, Atlanta, GA"

    viewbox = (
        f"{ATLANTA_BOUNDS['west']},{ATLANTA_BOUNDS['north']},"
        f"{ATLANTA_BOUNDS['east']},{ATLANTA_BOUNDS['south']}"
    )
    params = urllib.parse.urlencode(
        {
            "q": query,
            "format": "json",
            "limit": 5,
            "countrycodes": "us",
            "viewbox": viewbox,
            "bounded": 1,
        }
    )
    req = urllib.request.Request(
        f"{NOMINATIM_URL}?{params}",
        headers={"User-Agent": USER_AGENT},
    )

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            results = json.loads(resp.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    if not results:
        return None

    for hit in results:
        lat = float(hit["lat"])
        lng = float(hit["lon"])
        if is_in_atlanta_metro(lat, lng):
            return {
                "lat": lat,
                "lng": lng,
                "label": hit.get("display_name", query),
            }

    return None


def atlanta_location_error():
    return f"Location must be within the {ATLANTA_LABEL}."
