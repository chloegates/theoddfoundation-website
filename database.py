import math
import sqlite3
from datetime import datetime
from pathlib import Path

from stores import STORE_LOCATIONS, get_partner_dropoff_coords, get_store_coords, haversine_miles

DB_PATH = Path(__file__).parent / "odd_foundation.db"

MEALS_PER_POUND = 0.83
CO2_SAVED_PER_POUND = 1.9


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS food_listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            location TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            expiration_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'available',
            partner_name TEXT,
            claimed_at TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _ensure_columns(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_name TEXT NOT NULL,
            sender_role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    _seed_chat(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS volunteers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            is_student INTEGER NOT NULL DEFAULT 0,
            total_points INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS volunteer_activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volunteer_id INTEGER NOT NULL,
            activity_type TEXT NOT NULL,
            points INTEGER NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (volunteer_id) REFERENCES volunteers(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS redistribution_threads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            listing_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            location TEXT NOT NULL,
            supplier_org TEXT NOT NULL,
            partner_org TEXT NOT NULL,
            partner_type TEXT NOT NULL DEFAULT 'community_center',
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS redistribution_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id INTEGER NOT NULL,
            sender_name TEXT NOT NULL,
            sender_role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (thread_id) REFERENCES redistribution_threads(id)
        )
        """
    )
    _ensure_thread_tracking_columns(conn)
    conn.commit()
    conn.close()


def _seed_chat(conn):
    count = conn.execute("SELECT COUNT(*) FROM chat_messages").fetchone()[0]
    if count == 0:
        conn.execute(
            """
            INSERT INTO chat_messages (sender_name, sender_role, message, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                "Odd Foundation",
                "coordinator",
                "Welcome to the network chat! Stores and partners can coordinate pickups here.",
                datetime.now().isoformat(),
            ),
        )


def _ensure_columns(conn):
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(food_listings)").fetchall()
    }
    if "latitude" not in columns:
        conn.execute("ALTER TABLE food_listings ADD COLUMN latitude REAL")
    if "longitude" not in columns:
        conn.execute("ALTER TABLE food_listings ADD COLUMN longitude REAL")


def _ensure_thread_tracking_columns(conn):
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(redistribution_threads)").fetchall()
    }
    tracking_cols = {
        "pickup_lat": "REAL",
        "pickup_lng": "REAL",
        "dropoff_lat": "REAL",
        "dropoff_lng": "REAL",
        "tracking_status": "TEXT NOT NULL DEFAULT 'claimed'",
        "driver_name": "TEXT",
        "driver_lat": "REAL",
        "driver_lng": "REAL",
        "driver_updated_at": "TEXT",
        "eta_minutes": "INTEGER",
    }
    for name, col_type in tracking_cols.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE redistribution_threads ADD COLUMN {name} {col_type}")


def _offset_coords(lat, lng, miles=2.8, bearing_deg=48):
    r = 3958.8
    bearing = math.radians(bearing_deg)
    lat1 = math.radians(lat)
    lng1 = math.radians(lng)
    lat2 = math.asin(
        math.sin(lat1) * math.cos(miles / r)
        + math.cos(lat1) * math.sin(miles / r) * math.cos(bearing)
    )
    lng2 = lng1 + math.atan2(
        math.sin(bearing) * math.sin(miles / r) * math.cos(lat1),
        math.cos(miles / r) - math.sin(lat1) * math.sin(lat2),
    )
    return round(math.degrees(lat2), 6), round(math.degrees(lng2), 6)


def _estimate_eta_minutes(lat1, lng1, lat2, lng2, mph=22):
    miles = haversine_miles(lat1, lng1, lat2, lng2)
    return max(3, int(round((miles / mph) * 60)))


def add_listing(food_name, quantity, location, expiration_time, latitude=None, longitude=None):
    if latitude is None or longitude is None:
        latitude, longitude = get_store_coords(location)

    conn = get_db()
    conn.execute(
        """
        INSERT INTO food_listings
            (food_name, quantity, location, latitude, longitude, expiration_time, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            food_name,
            quantity,
            location,
            latitude,
            longitude,
            expiration_time,
            datetime.now().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def get_available_listings():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT * FROM food_listings
        WHERE status = 'available'
        ORDER BY expiration_time ASC
        """
    ).fetchall()
    conn.close()
    return rows


def get_all_listings():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM food_listings ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return rows


def claim_listing(listing_id, partner_name, partner_type="community_center"):
    conn = get_db()
    listing = conn.execute(
        "SELECT * FROM food_listings WHERE id = ? AND status = 'available'",
        (listing_id,),
    ).fetchone()
    if not listing:
        conn.close()
        return None

    claimed_at = datetime.now().isoformat()
    conn.execute(
        """
        UPDATE food_listings
        SET status = 'claimed', partner_name = ?, claimed_at = ?
        WHERE id = ?
        """,
        (partner_name, claimed_at, listing_id),
    )
    thread_id = _create_redistribution_thread(
        conn,
        listing,
        partner_name,
        partner_type,
    )
    conn.commit()
    conn.close()
    return thread_id


REDISTRIBUTION_ROLES = ("supplier", "community", "university", "coordinator")
PARTNER_TYPES = ("community_center", "university")


def _create_redistribution_thread(conn, listing, partner_name, partner_type):
    now = datetime.now().isoformat()
    pickup_lat = listing["latitude"]
    pickup_lng = listing["longitude"]
    if pickup_lat is None or pickup_lng is None:
        pickup_lat, pickup_lng = get_store_coords(listing["location"])
    dropoff_lat, dropoff_lng, _dropoff_name = get_partner_dropoff_coords(
        partner_type, partner_name, pickup_lat, pickup_lng
    )
    eta = _estimate_eta_minutes(pickup_lat, pickup_lng, dropoff_lat, dropoff_lng)

    conn.execute(
        """
        INSERT INTO redistribution_threads
            (listing_id, food_name, quantity, location, supplier_org,
             partner_org, partner_type, status, pickup_lat, pickup_lng,
             dropoff_lat, dropoff_lng, tracking_status, eta_minutes,
             created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, 'claimed', ?, ?, ?)
        """,
        (
            listing["id"],
            listing["food_name"],
            listing["quantity"],
            listing["location"],
            listing["location"],
            partner_name,
            partner_type,
            pickup_lat,
            pickup_lng,
            dropoff_lat,
            dropoff_lng,
            eta,
            now,
            now,
        ),
    )
    thread_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    partner_label = "university" if partner_type == "university" else "community center"
    intro = (
        f"{partner_name} ({partner_label}) claimed {listing['food_name']} "
        f"({listing['quantity']} lbs) from {listing['location']}. "
        "The supplier will dispatch a delivery truck to your organization — track it live here."
    )
    conn.execute(
        """
        INSERT INTO redistribution_messages
            (thread_id, sender_name, sender_role, message, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (thread_id, "Odd Foundation", "coordinator", intro, now),
    )
    return thread_id


def get_redistribution_threads(status=None):
    conn = get_db()
    query = """
        SELECT t.*,
               (
                   SELECT message FROM redistribution_messages
                   WHERE thread_id = t.id
                   ORDER BY created_at DESC
                   LIMIT 1
               ) AS last_message,
               (
                   SELECT created_at FROM redistribution_messages
                   WHERE thread_id = t.id
                   ORDER BY created_at DESC
                   LIMIT 1
               ) AS last_message_at
        FROM redistribution_threads t
    """
    params = []
    if status:
        query += " WHERE t.status = ?"
        params.append(status)
    query += " ORDER BY t.updated_at DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [_thread_row_to_dict(row) for row in rows]


def get_redistribution_thread(thread_id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return _thread_row_to_dict(row)


TRACKING_STATUSES = ("claimed", "en_route", "at_pickup", "delivering", "delivered")
TRACKING_STATUS_LABELS = {
    "claimed": "Delivery scheduled",
    "en_route": "Supplier truck dispatched",
    "at_pickup": "Loading at supplier",
    "delivering": "Delivering to partner",
    "delivered": "Delivered to partner",
}


def _thread_row_to_dict(row):
    data = {
        "id": row["id"],
        "listing_id": row["listing_id"],
        "food_name": row["food_name"],
        "quantity": row["quantity"],
        "location": row["location"],
        "supplier_org": row["supplier_org"],
        "partner_org": row["partner_org"],
        "partner_type": row["partner_type"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "last_message": row["last_message"] if "last_message" in row.keys() else None,
        "last_message_at": row["last_message_at"] if "last_message_at" in row.keys() else None,
    }
    keys = row.keys()
    for field in (
        "pickup_lat", "pickup_lng", "dropoff_lat", "dropoff_lng",
        "tracking_status", "driver_name", "driver_lat", "driver_lng",
        "driver_updated_at", "eta_minutes",
    ):
        if field in keys:
            data[field] = row[field]
    return data


def get_redistribution_messages(thread_id, since_id=0, limit=200):
    conn = get_db()
    rows = conn.execute(
        """
        SELECT id, sender_name, sender_role, message, created_at
        FROM redistribution_messages
        WHERE thread_id = ? AND id > ?
        ORDER BY created_at ASC
        LIMIT ?
        """,
        (thread_id, since_id, limit),
    ).fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "sender_name": row["sender_name"],
            "sender_role": row["sender_role"],
            "message": row["message"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def add_redistribution_message(thread_id, sender_name, sender_role, message):
    if sender_role not in REDISTRIBUTION_ROLES:
        sender_role = "community"

    conn = get_db()
    thread = conn.execute(
        "SELECT id FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    if not thread:
        conn.close()
        return None

    now = datetime.now().isoformat()
    conn.execute(
        """
        INSERT INTO redistribution_messages
            (thread_id, sender_name, sender_role, message, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (thread_id, sender_name.strip(), sender_role, message.strip(), now),
    )
    conn.execute(
        """
        UPDATE redistribution_threads
        SET updated_at = ?
        WHERE id = ?
        """,
        (now, thread_id),
    )
    conn.commit()
    message_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return message_id


def _backfill_thread_coords(conn, row):
    pickup_lat = row["pickup_lat"] if "pickup_lat" in row.keys() else None
    if pickup_lat is not None and row["dropoff_lat"] is not None:
        return pickup_lat, row["pickup_lng"], row["dropoff_lat"], row["dropoff_lng"]

    listing = conn.execute(
        "SELECT latitude, longitude, location FROM food_listings WHERE id = ?",
        (row["listing_id"],),
    ).fetchone()
    if listing and listing["latitude"] is not None:
        pickup_lat, pickup_lng = listing["latitude"], listing["longitude"]
    else:
        pickup_lat, pickup_lng = get_store_coords(row["location"])
    dropoff_lat, dropoff_lng, _dropoff_name = get_partner_dropoff_coords(
        partner_type, partner_name, pickup_lat, pickup_lng
    )
    conn.execute(
        """
        UPDATE redistribution_threads
        SET pickup_lat = ?, pickup_lng = ?, dropoff_lat = ?, dropoff_lng = ?,
            tracking_status = COALESCE(tracking_status, 'claimed'),
            eta_minutes = COALESCE(eta_minutes, ?)
        WHERE id = ?
        """,
        (
            pickup_lat,
            pickup_lng,
            dropoff_lat,
            dropoff_lng,
            _estimate_eta_minutes(pickup_lat, pickup_lng, dropoff_lat, dropoff_lng),
            row["id"],
        ),
    )
    return pickup_lat, pickup_lng, dropoff_lat, dropoff_lng


def _infer_tracking_status(row, driver_lat, driver_lng):
    status = row["tracking_status"] or "claimed"
    if status == "delivered" or driver_lat is None:
        return status

    pickup_lat = row["pickup_lat"]
    pickup_lng = row["pickup_lng"]
    dropoff_lat = row["dropoff_lat"]
    dropoff_lng = row["dropoff_lng"]

    to_pickup = haversine_miles(driver_lat, driver_lng, pickup_lat, pickup_lng)
    to_dropoff = haversine_miles(driver_lat, driver_lng, dropoff_lat, dropoff_lng)
    at_pickup = haversine_miles(pickup_lat, pickup_lng, driver_lat, driver_lng)

    if status in ("claimed", "en_route") and to_pickup <= 0.15:
        return "at_pickup"
    if status in ("at_pickup", "delivering") and to_dropoff <= 0.15:
        return "delivered"
    if status == "at_pickup" and at_pickup > 0.2:
        return "delivering"
    if status == "claimed" and driver_lat is not None:
        return "en_route"
    return status


def get_active_tracking_deliveries():
    conn = get_db()
    rows = conn.execute(
        """
        SELECT * FROM redistribution_threads
        WHERE COALESCE(tracking_status, 'claimed') != 'delivered'
        ORDER BY updated_at DESC
        """
    ).fetchall()
    results = []
    for row in rows:
        _backfill_thread_coords(conn, row)
        refreshed = conn.execute(
            "SELECT * FROM redistribution_threads WHERE id = ?",
            (row["id"],),
        ).fetchone()
        results.append(_tracking_payload(refreshed))
    conn.commit()
    conn.close()
    return results


def get_tracking_detail(thread_id):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    if not row:
        conn.close()
        return None
    _backfill_thread_coords(conn, row)
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    conn.commit()
    conn.close()
    return _tracking_payload(row)


def _tracking_payload(row):
    data = _thread_row_to_dict(row)
    driver_lat = data.get("driver_lat")
    driver_lng = data.get("driver_lng")
    pickup_lat = data.get("pickup_lat")
    pickup_lng = data.get("pickup_lng")
    dropoff_lat = data.get("dropoff_lat")
    dropoff_lng = data.get("dropoff_lng")

    target_lat, target_lng = pickup_lat, pickup_lng
    status = data.get("tracking_status") or "claimed"
    if status in ("delivering", "delivered"):
        target_lat, target_lng = dropoff_lat, dropoff_lng
    elif status == "at_pickup":
        target_lat, target_lng = dropoff_lat, dropoff_lng

    eta = data.get("eta_minutes")
    if driver_lat is not None and target_lat is not None:
        eta = _estimate_eta_minutes(driver_lat, driver_lng, target_lat, target_lng)

    data["eta_minutes"] = eta
    data["status_label"] = TRACKING_STATUS_LABELS.get(status, status)
    data["tracking_steps"] = [
        {"key": key, "label": TRACKING_STATUS_LABELS[key], "done": _step_done(status, key)}
        for key in TRACKING_STATUSES
    ]
    return data


def _step_done(current, step):
    order = list(TRACKING_STATUSES)
    return order.index(current) >= order.index(step)


def update_driver_location(thread_id, driver_name, lat, lng):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    if not row:
        conn.close()
        return None

    _backfill_thread_coords(conn, row)
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()

    status = _infer_tracking_status(row, lat, lng)
    now = datetime.now().isoformat()
    target_lat, target_lng = row["pickup_lat"], row["pickup_lng"]
    if status in ("delivering", "delivered"):
        target_lat, target_lng = row["dropoff_lat"], row["dropoff_lng"]
    eta = _estimate_eta_minutes(lat, lng, target_lat, target_lng)

    conn.execute(
        """
        UPDATE redistribution_threads
        SET driver_name = ?, driver_lat = ?, driver_lng = ?,
            driver_updated_at = ?, tracking_status = ?, eta_minutes = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (driver_name.strip(), lat, lng, now, status, eta, now, thread_id),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    conn.close()
    return _tracking_payload(row)


def update_tracking_status(thread_id, status):
    if status not in TRACKING_STATUSES:
        return None

    conn = get_db()
    row = conn.execute(
        "SELECT id FROM redistribution_threads WHERE id = ?",
        (thread_id,),
    ).fetchone()
    if not row:
        conn.close()
        return None

    now = datetime.now().isoformat()
    conn.execute(
        """
        UPDATE redistribution_threads
        SET tracking_status = ?, updated_at = ?
        WHERE id = ?
        """,
        (status, now, thread_id),
    )
    conn.commit()
    conn.close()
    return get_tracking_detail(thread_id)


def get_impact_metrics():
    conn = get_db()
    claimed = conn.execute(
        """
        SELECT quantity, partner_name FROM food_listings
        WHERE status = 'claimed'
        """
    ).fetchall()
    conn.close()

    total_pounds = sum(row["quantity"] for row in claimed)
    meals_created = round(total_pounds * MEALS_PER_POUND)
    co2_saved = round(total_pounds * CO2_SAVED_PER_POUND, 1)
    partners = {row["partner_name"] for row in claimed if row["partner_name"]}

    return {
        "total_pounds": round(total_pounds, 1),
        "meals_created": meals_created,
        "co2_saved": co2_saved,
        "partner_count": len(partners),
        "total_claimed": len(claimed),
        "total_available": len(get_available_listings()),
    }


def get_surplus_map_data(
    user_lat=None, user_lng=None, radius_miles=25, surplus_only=False
):
    listings = get_available_listings()
    surplus_by_location = {}

    for row in listings:
        location = row["location"]
        if location not in surplus_by_location:
            surplus_by_location[location] = {
                "total_lbs": 0,
                "listing_count": 0,
                "items": [],
            }
        surplus_by_location[location]["total_lbs"] += row["quantity"]
        surplus_by_location[location]["listing_count"] += 1
        surplus_by_location[location]["items"].append(
            {"name": row["food_name"], "quantity": row["quantity"]}
        )

    result = []
    for name, info in STORE_LOCATIONS.items():
        surplus = surplus_by_location.get(
            name, {"total_lbs": 0, "listing_count": 0, "items": []}
        )
        entry = {
            "location": name,
            "lat": info["lat"],
            "lng": info["lng"],
            "type": info["type"],
            "chain": info["chain"],
            "address": info["address"],
            "total_lbs": round(surplus["total_lbs"], 1),
            "listing_count": surplus["listing_count"],
            "items": surplus["items"],
            "has_surplus": surplus["listing_count"] > 0,
            "distance_miles": None,
        }

        if user_lat is not None and user_lng is not None:
            entry["distance_miles"] = round(
                haversine_miles(user_lat, user_lng, info["lat"], info["lng"]), 1
            )

        result.append(entry)

    if user_lat is not None and user_lng is not None:
        result = [s for s in result if s["distance_miles"] <= radius_miles]
        result.sort(key=lambda s: s["distance_miles"])

        if surplus_only:
            result = [s for s in result if s["has_surplus"]]

    return result


def get_store_options():
    from stores import get_store_options as _get_store_options

    return _get_store_options()


def add_chat_message(sender_name, sender_role, message):
    conn = get_db()
    conn.execute(
        """
        INSERT INTO chat_messages (sender_name, sender_role, message, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (sender_name, sender_role, message, datetime.now().isoformat()),
    )
    conn.commit()
    message_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return message_id


def get_chat_messages(since_id=0, limit=100):
    conn = get_db()
    rows = conn.execute(
        """
        SELECT id, sender_name, sender_role, message, created_at
        FROM chat_messages
        WHERE id > ?
        ORDER BY created_at ASC
        LIMIT ?
        """,
        (since_id, limit),
    ).fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "sender_name": row["sender_name"],
            "sender_role": row["sender_role"],
            "message": row["message"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


VOLUNTEER_ACTIVITY_POINTS = {
    "driving": 40,
    "delivering": 50,
    "distributing": 35,
    "gardening": 30,
}

VOLUNTEER_MILESTONES = [200, 500, 1000]


def get_activity_points(activity_type):
    return VOLUNTEER_ACTIVITY_POINTS.get(activity_type, 0)


def get_or_create_volunteer(name, is_student=False):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM volunteers WHERE LOWER(name) = LOWER(?)",
        (name.strip(),),
    ).fetchone()
    if row:
        conn.close()
        return dict(row)

    conn.execute(
        """
        INSERT INTO volunteers (name, is_student, total_points, created_at)
        VALUES (?, ?, 0, ?)
        """,
        (name.strip(), 1 if is_student else 0, datetime.now().isoformat()),
    )
    conn.commit()
    volunteer_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    row = conn.execute(
        "SELECT * FROM volunteers WHERE id = ?",
        (volunteer_id,),
    ).fetchone()
    conn.close()
    return dict(row)


def log_volunteer_activity(name, activity_type, description="", is_student=False):
    points = get_activity_points(activity_type)
    if points <= 0:
        return None

    volunteer = get_or_create_volunteer(name, is_student)
    conn = get_db()
    conn.execute(
        """
        INSERT INTO volunteer_activities
            (volunteer_id, activity_type, points, description, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            volunteer["id"],
            activity_type,
            points,
            description.strip() or None,
            datetime.now().isoformat(),
        ),
    )
    conn.execute(
        """
        UPDATE volunteers
        SET total_points = total_points + ?, is_student = ?
        WHERE id = ?
        """,
        (points, 1 if is_student else volunteer["is_student"], volunteer["id"]),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM volunteers WHERE id = ?",
        (volunteer["id"],),
    ).fetchone()
    conn.close()
    return get_volunteer_profile(row["name"])


def get_volunteer_profile(name):
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM volunteers WHERE LOWER(name) = LOWER(?)",
        (name.strip(),),
    ).fetchone()
    if not row:
        conn.close()
        return None

    activities = conn.execute(
        """
        SELECT activity_type, points, description, created_at
        FROM volunteer_activities
        WHERE volunteer_id = ?
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (row["id"],),
    ).fetchall()
    conn.close()

    total_points = row["total_points"]
    next_milestone = next(
        (m for m in VOLUNTEER_MILESTONES if total_points < m),
        None,
    )
    earned_milestones = [m for m in VOLUNTEER_MILESTONES if total_points >= m]

    return {
        "name": row["name"],
        "is_student": bool(row["is_student"]),
        "total_points": total_points,
        "next_milestone": next_milestone,
        "points_to_next": (next_milestone - total_points) if next_milestone else 0,
        "earned_milestones": earned_milestones,
        "activities": [
            {
                "activity_type": a["activity_type"],
                "points": a["points"],
                "description": a["description"],
                "created_at": a["created_at"],
            }
            for a in activities
        ],
    }


def get_volunteer_leaderboard(limit=5):
    conn = get_db()
    rows = conn.execute(
        """
        SELECT name, total_points, is_student
        FROM volunteers
        WHERE total_points > 0
        ORDER BY total_points DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
