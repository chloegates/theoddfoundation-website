import math

# Atlanta, GA metro — grocery stores and nearby partner farms
STORE_LOCATIONS = {
    # Publix
    "Publix — Midtown": {
        "lat": 33.7850, "lng": -84.3750,
        "type": "grocery", "chain": "Publix",
        "address": "1001 Piedmont Ave NE, Atlanta, GA",
    },
    "Publix — Virginia Highland": {
        "lat": 33.7890, "lng": -84.3540,
        "type": "grocery", "chain": "Publix",
        "address": "1062 Saint Charles Ave NE, Atlanta, GA",
    },
    "Publix — Buckhead": {
        "lat": 33.8470, "lng": -84.3680,
        "type": "grocery", "chain": "Publix",
        "address": "3403 Peachtree Rd NE, Atlanta, GA",
    },
    # Kroger
    "Kroger — Ponce de Leon": {
        "lat": 33.7760, "lng": -84.3520,
        "type": "grocery", "chain": "Kroger",
        "address": "800 Ponce de Leon Ave NE, Atlanta, GA",
    },
    "Kroger — Edgewood": {
        "lat": 33.7550, "lng": -84.3480,
        "type": "grocery", "chain": "Kroger",
        "address": "1424 Church St NE, Atlanta, GA",
    },
    "Kroger — Decatur": {
        "lat": 33.7640, "lng": -84.2780,
        "type": "grocery", "chain": "Kroger",
        "address": "2559 Lawrenceville Hwy, Decatur, GA",
    },
    # Walmart
    "Walmart — Howell Mill": {
        "lat": 33.8050, "lng": -84.4120,
        "type": "grocery", "chain": "Walmart",
        "address": "1801 Howell Mill Rd NW, Atlanta, GA",
    },
    "Walmart — East Point": {
        "lat": 33.6790, "lng": -84.4390,
        "type": "grocery", "chain": "Walmart",
        "address": "3520 Main St, East Point, GA",
    },
    # Whole Foods
    "Whole Foods — Atlantic Station": {
        "lat": 33.7930, "lng": -84.3680,
        "type": "grocery", "chain": "Whole Foods",
        "address": "1389 Lenox Rd NE, Atlanta, GA",
    },
    "Whole Foods — Buckhead": {
        "lat": 33.8390, "lng": -84.3840,
        "type": "grocery", "chain": "Whole Foods",
        "address": "77 W Paces Ferry Rd NW, Atlanta, GA",
    },
    # Trader Joe's
    "Trader Joe's — Buckhead": {
        "lat": 33.8480, "lng": -84.3620,
        "type": "grocery", "chain": "Trader Joe's",
        "address": "3535 Peachtree Rd NE, Atlanta, GA",
    },
    "Trader Joe's — Decatur": {
        "lat": 33.7890, "lng": -84.3020,
        "type": "grocery", "chain": "Trader Joe's",
        "address": "2165 N Decatur Rd, Decatur, GA",
    },
    # Aldi
    "Aldi — West End": {
        "lat": 33.7350, "lng": -84.4120,
        "type": "grocery", "chain": "Aldi",
        "address": "845 Cascade Ave SW, Atlanta, GA",
    },
    "Aldi — Chamblee": {
        "lat": 33.8910, "lng": -84.2820,
        "type": "grocery", "chain": "Aldi",
        "address": "5008 Buford Hwy NE, Chamblee, GA",
    },
    # Costco
    "Costco — West Midtown": {
        "lat": 33.8380, "lng": -84.3710,
        "type": "grocery", "chain": "Costco",
        "address": "500 Pharr Rd NE, Atlanta, GA",
    },
    # Sprouts
    "Sprouts — Dunwoody": {
        "lat": 33.9280, "lng": -84.3420,
        "type": "grocery", "chain": "Sprouts",
        "address": "4690 Ashford Dunwoody Rd, Dunwoody, GA",
    },
    # Local markets
    "Buford Highway Farmers Market": {
        "lat": 33.8950, "lng": -84.2680,
        "type": "grocery", "chain": "Farmers Market",
        "address": "5600 Buford Hwy NE, Doraville, GA",
    },
    "Dekalb Farmers Market": {
        "lat": 33.7910, "lng": -84.2780,
        "type": "grocery", "chain": "Farmers Market",
        "address": "3000 E Ponce de Leon Ave, Decatur, GA",
    },
    # Farms
    "Truly Living Well Farm": {
        "lat": 33.7340, "lng": -84.4180,
        "type": "farm", "chain": "Farm",
        "address": "324 Lawton St SW, Atlanta, GA",
    },
    "Aluma Farm": {
        "lat": 33.7310, "lng": -84.3620,
        "type": "farm", "chain": "Farm",
        "address": "1043 Memorial Dr SE, Atlanta, GA",
    },
    "Love is Love Farm": {
        "lat": 33.7750, "lng": -84.2950,
        "type": "farm", "chain": "Farm",
        "address": "Decatur, GA",
    },
    "Freeman's Mill Farm": {
        "lat": 33.6520, "lng": -84.0520,
        "type": "farm", "chain": "Farm",
        "address": "Conyers, GA",
    },
    "Stonebranch Microfarm": {
        "lat": 33.7480, "lng": -84.3120,
        "type": "farm", "chain": "Farm",
        "address": "Atlanta, GA",
    },
}

MAP_CENTER = {"lat": 33.7750, "lng": -84.3650}

# Greater Atlanta metro — keeps maps, search, and GPS tracking local
ATLANTA_BOUNDS = {
    "south": 33.55,
    "north": 34.05,
    "west": -84.65,
    "east": -83.85,
}
ATLANTA_MAX_RADIUS_MILES = 30
ATLANTA_LABEL = "Atlanta metro area"

# Leaflet maxBounds: [[south, west], [north, east]]
MAP_BOUNDS = [
    [ATLANTA_BOUNDS["south"], ATLANTA_BOUNDS["west"]],
    [ATLANTA_BOUNDS["north"], ATLANTA_BOUNDS["east"]],
]

PARTNER_LOCATIONS = {
    "university": [
        {"name": "Georgia State University", "lat": 33.7530, "lng": -84.3850},
        {"name": "Georgia Tech", "lat": 33.7754, "lng": -84.3963},
        {"name": "Emory University", "lat": 33.7925, "lng": -84.3236},
        {"name": "Clark Atlanta University", "lat": 33.7489, "lng": -84.4117},
        {"name": "Spelman College", "lat": 33.7454, "lng": -84.4114},
    ],
    "community_center": [
        {"name": "Atlanta Community Food Bank", "lat": 33.7715, "lng": -84.4276},
        {"name": "Emmaus House", "lat": 33.7335, "lng": -84.3845},
        {"name": "Latin American Association", "lat": 33.8510, "lng": -84.3310},
        {"name": "Historic Westin Heights", "lat": 33.7390, "lng": -84.4850},
        {"name": "Berean Community Center", "lat": 33.6560, "lng": -84.4490},
    ],
}


def is_in_atlanta_metro(lat, lng):
    if lat is None or lng is None:
        return False
    return (
        ATLANTA_BOUNDS["south"] <= lat <= ATLANTA_BOUNDS["north"]
        and ATLANTA_BOUNDS["west"] <= lng <= ATLANTA_BOUNDS["east"]
    )


def haversine_miles(lat1, lng1, lat2, lng2):
    r = 3958.8
    lat1, lng1, lat2, lng2 = map(math.radians, [lat1, lng1, lat2, lng2])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


def get_partner_dropoff_coords(partner_type, partner_name, pickup_lat, pickup_lng):
    pool = PARTNER_LOCATIONS.get(partner_type) or PARTNER_LOCATIONS["community_center"]
    if pickup_lat is not None and pickup_lng is not None:
        nearest = min(
            pool,
            key=lambda site: haversine_miles(pickup_lat, pickup_lng, site["lat"], site["lng"]),
        )
        return nearest["lat"], nearest["lng"], nearest["name"]

    if partner_name:
        idx = sum(ord(c) for c in partner_name) % len(pool)
        site = pool[idx]
        return site["lat"], site["lng"], site["name"]

    site = pool[0]
    return site["lat"], site["lng"], site["name"]

CHAIN_COLORS = {
    "Publix": {"base": "#0068b3", "border": "#004d87"},
    "Kroger": {"base": "#004c97", "border": "#003366"},
    "Walmart": {"base": "#0071ce", "border": "#004f9a"},
    "Whole Foods": {"base": "#2d6a4f", "border": "#1b4332"},
    "Trader Joe's": {"base": "#c8102e", "border": "#8b0a1f"},
    "Aldi": {"base": "#f57c00", "border": "#c45c00"},
    "Costco": {"base": "#e31837", "border": "#a81028"},
    "Sprouts": {"base": "#4a7729", "border": "#35561d"},
    "Farmers Market": {"base": "#8b4513", "border": "#5c2e0a"},
    "Farm": {"base": "#6b8e23", "border": "#4a6318"},
}


def get_store_coords(location):
    store = STORE_LOCATIONS.get(location)
    if store:
        return store["lat"], store["lng"]
    return None, None


def get_store_info(location):
    return STORE_LOCATIONS.get(location)


def get_store_options():
    grocery = {}
    farms = []
    for name, info in STORE_LOCATIONS.items():
        entry = {"name": name, "address": info["address"]}
        if info["type"] == "farm":
            farms.append(entry)
        else:
            chain = info["chain"]
            grocery.setdefault(chain, []).append(entry)
    return {"grocery": grocery, "farms": farms}
