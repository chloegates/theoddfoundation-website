from datetime import datetime
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, url_for

load_dotenv()

import database as db
from ai_chatbot import get_ai_reply
from geocode import atlanta_location_error, geocode_location
from stores import (
    ATLANTA_LABEL,
    ATLANTA_MAX_RADIUS_MILES,
    MAP_BOUNDS,
    MAP_CENTER,
    is_in_atlanta_metro,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "odd-foundation-dev-key")


def time_remaining(expiration_time):
    try:
        expiry = datetime.fromisoformat(expiration_time)
    except ValueError:
        return "Unknown"
    delta = expiry - datetime.now()
    if delta.total_seconds() <= 0:
        return "Expired"
    hours, remainder = divmod(int(delta.total_seconds()), 3600)
    minutes = remainder // 60
    if hours >= 24:
        days = hours // 24
        return f"{days}d {hours % 24}h"
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


@app.before_request
def ensure_db():
    db.init_db()


@app.route("/")
def index():
    return redirect(url_for("home"))


@app.route("/home")
def home():
    return render_template("home.html", metrics=db.get_impact_metrics())


@app.route("/store", methods=["GET", "POST"])
def store():
    message = None
    error = None

    if request.method == "POST":
        food_name = request.form.get("food_name", "").strip()
        quantity = request.form.get("quantity", "").strip()
        location = request.form.get("location", "").strip()
        expiration_time = request.form.get("expiration_time", "").strip()

        if not all([food_name, quantity, location, expiration_time]):
            error = "All fields are required."
        else:
            try:
                qty = float(quantity)
                if qty <= 0:
                    raise ValueError
            except ValueError:
                error = "Quantity must be a positive number."
            else:
                db.add_listing(food_name, qty, location, expiration_time)
                message = f'"{food_name}" listed successfully and is now visible to partners.'

    return render_template(
        "store.html",
        message=message,
        error=error,
        stores=db.get_store_options(),
    )


@app.route("/partner")
def partner():
    listings = []
    for row in db.get_available_listings():
        listings.append(
            {
                "id": row["id"],
                "food_name": row["food_name"],
                "quantity": row["quantity"],
                "location": row["location"],
                "expiration_time": row["expiration_time"],
                "time_remaining": time_remaining(row["expiration_time"]),
            }
        )
    return render_template("partner.html", listings=listings)


@app.route("/partner/claim/<int:listing_id>", methods=["POST"])
def claim_listing(listing_id):
    partner_name = request.form.get("partner_name", "").strip()
    partner_type = request.form.get("partner_type", "community_center").strip()
    if partner_type not in db.PARTNER_TYPES:
        partner_type = "community_center"

    if not partner_name:
        return redirect(url_for("partner"))

    thread_id = db.claim_listing(listing_id, partner_name, partner_type)
    if thread_id:
        return redirect(url_for("messages", thread_id=thread_id, claimed=1))
    return redirect(url_for("partner"))


@app.route("/dashboard")
def dashboard():
    metrics = db.get_impact_metrics()
    map_data = db.get_surplus_map_data()
    chat_messages = db.get_chat_messages()
    active_tracking = db.get_active_tracking_deliveries()
    return render_template(
        "dashboard.html",
        metrics=metrics,
        map_data=map_data,
        map_center=MAP_CENTER,
        map_bounds=MAP_BOUNDS,
        atlanta_max_radius=ATLANTA_MAX_RADIUS_MILES,
        chat_messages=chat_messages,
        active_tracking=active_tracking,
    )


@app.route("/api/metrics")
def api_metrics():
    return jsonify(db.get_impact_metrics())


@app.route("/api/map")
def api_map():
    user_lat = request.args.get("lat", type=float)
    user_lng = request.args.get("lng", type=float)
    radius = min(request.args.get("radius", 25, type=float), ATLANTA_MAX_RADIUS_MILES)
    surplus_only = request.args.get("surplus_only", "false").lower() == "true"

    if user_lat is not None and user_lng is not None:
        if not is_in_atlanta_metro(user_lat, user_lng):
            return jsonify({"error": atlanta_location_error()}), 400

    stores = db.get_surplus_map_data(
        user_lat=user_lat,
        user_lng=user_lng,
        radius_miles=radius,
        surplus_only=surplus_only,
    )
    return jsonify(stores)


@app.route("/api/geocode")
def api_geocode():
    query = request.args.get("q", "").strip()
    zip_code = request.args.get("zip", "").strip()
    city = request.args.get("city", "").strip()
    state = request.args.get("state", "").strip()
    address = request.args.get("address", "").strip()

    if not query:
        if address and city and state:
            query = f"{address}, {city}, {state}"
            if zip_code:
                query += f" {zip_code}"
        elif zip_code:
            query = zip_code
        elif city and state:
            query = f"{city}, {state}"
        else:
            parts = [p for p in [address, city, state, zip_code] if p]
            query = ", ".join(parts)

    if not query:
        return jsonify({"error": "Location is required."}), 400

    result = geocode_location(query)
    if not result:
        return jsonify({"error": f"Could not find that location in the {ATLANTA_LABEL}."}), 404

    return jsonify(result)


@app.route("/api/chat", methods=["GET"])
def api_chat_get():
    since_id = request.args.get("since", 0, type=int)
    return jsonify(db.get_chat_messages(since_id=since_id))


@app.route("/api/chat", methods=["POST"])
def api_chat_post():
    data = request.get_json(silent=True) or {}
    sender_name = (data.get("sender_name") or "").strip()
    sender_role = (data.get("sender_role") or "").strip()
    message = (data.get("message") or "").strip()

    if not sender_name or not message:
        return jsonify({"error": "Name and message are required."}), 400

    if sender_role not in ("store", "partner", "coordinator"):
        sender_role = "partner"

    message_id = db.add_chat_message(sender_name, sender_role, message)
    return jsonify({"id": message_id, "success": True})


@app.route("/api/ai-chat", methods=["POST"])
def api_ai_chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    history = data.get("history") or []

    if not message:
        return jsonify({"error": "Message is required."}), 400

    if len(message) > 1000:
        return jsonify({"error": "Message is too long."}), 400

    result = get_ai_reply(message, history)
    if result.get("error"):
        return jsonify(result), 502
    return jsonify(result)


@app.route("/api/ai-chat/status")
def api_ai_chat_status():
    import os
    key_set = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    return jsonify({
        "openai_configured": key_set,
        "model": "gpt-4o-mini" if key_set else None,
    })


@app.route("/garden")
def garden():
    metrics = db.get_impact_metrics()
    return render_template("garden.html", metrics=metrics)


@app.route("/rewards", methods=["GET", "POST"])
def rewards():
    message = None
    error = None
    profile = None
    volunteer_name = request.args.get("name", "").strip()

    if request.method == "POST":
        action = request.form.get("action", "log")
        volunteer_name = request.form.get("volunteer_name", "").strip()
        is_student = request.form.get("is_student") == "on"

        if action == "lookup":
            if not volunteer_name:
                error = "Enter your name to view your points."
            else:
                profile = db.get_volunteer_profile(volunteer_name)
                if not profile:
                    error = "No volunteer record found yet. Log your first activity below."
        else:
            activity_type = request.form.get("activity_type", "").strip()
            description = request.form.get("description", "").strip()

            if not volunteer_name:
                error = "Your name is required."
            elif activity_type not in db.VOLUNTEER_ACTIVITY_POINTS:
                error = "Choose a valid activity type."
            else:
                profile = db.log_volunteer_activity(
                    volunteer_name,
                    activity_type,
                    description,
                    is_student=is_student,
                )
                message = f"+{db.get_activity_points(activity_type)} points logged for {activity_type}."

    elif volunteer_name:
        profile = db.get_volunteer_profile(volunteer_name)

    return render_template(
        "rewards.html",
        message=message,
        error=error,
        profile=profile,
        volunteer_name=volunteer_name,
        activity_points=db.VOLUNTEER_ACTIVITY_POINTS,
        milestones=db.VOLUNTEER_MILESTONES,
        leaderboard=db.get_volunteer_leaderboard(),
    )


@app.route("/api/volunteer/<name>")
def api_volunteer(name):
    profile = db.get_volunteer_profile(name)
    if not profile:
        return jsonify({"error": "Volunteer not found."}), 404
    return jsonify(profile)


@app.route("/messages")
@app.route("/messages/<int:thread_id>")
def messages(thread_id=None):
    threads = db.get_redistribution_threads()
    active_thread = None
    thread_messages = []

    if thread_id:
        active_thread = db.get_redistribution_thread(thread_id)
        if active_thread:
            thread_messages = db.get_redistribution_messages(thread_id)
        else:
            thread_id = None

    claimed = request.args.get("claimed") == "1"

    return render_template(
        "messages.html",
        threads=threads,
        active_thread=active_thread,
        thread_id=thread_id,
        thread_messages=thread_messages,
        claimed=claimed,
        tracking=db.get_tracking_detail(thread_id) if thread_id and active_thread else None,
        map_bounds=MAP_BOUNDS,
    )


@app.route("/api/tracking")
def api_tracking_list():
    return jsonify(db.get_active_tracking_deliveries())


@app.route("/api/tracking/<int:thread_id>")
def api_tracking_detail(thread_id):
    detail = db.get_tracking_detail(thread_id)
    if not detail:
        return jsonify({"error": "Tracking not found."}), 404
    return jsonify(detail)


@app.route("/api/tracking/<int:thread_id>/location", methods=["POST"])
def api_tracking_location(thread_id):
    data = request.get_json(silent=True) or {}
    driver_name = (data.get("driver_name") or "").strip()
    lat = data.get("lat")
    lng = data.get("lng")

    if not driver_name:
        return jsonify({"error": "Supplier truck ID or driver name is required."}), 400
    try:
        lat = float(lat)
        lng = float(lng)
    except (TypeError, ValueError):
        return jsonify({"error": "Valid latitude and longitude are required."}), 400

    if not is_in_atlanta_metro(lat, lng):
        return jsonify({"error": atlanta_location_error()}), 400

    detail = db.update_driver_location(thread_id, driver_name, lat, lng)
    if not detail:
        return jsonify({"error": "Tracking not found."}), 404
    return jsonify(detail)


@app.route("/api/tracking/<int:thread_id>/status", methods=["POST"])
def api_tracking_status(thread_id):
    data = request.get_json(silent=True) or {}
    status = (data.get("status") or "").strip()
    detail = db.update_tracking_status(thread_id, status)
    if not detail:
        return jsonify({"error": "Invalid status or tracking not found."}), 400
    return jsonify(detail)


@app.route("/api/messages/threads")
def api_message_threads():
    status = request.args.get("status")
    return jsonify(db.get_redistribution_threads(status=status))


@app.route("/api/messages/<int:thread_id>")
def api_thread_messages(thread_id):
    since_id = request.args.get("since", 0, type=int)
    thread = db.get_redistribution_thread(thread_id)
    if not thread:
        return jsonify({"error": "Thread not found."}), 404
    return jsonify({
        "thread": thread,
        "messages": db.get_redistribution_messages(thread_id, since_id=since_id),
    })


@app.route("/api/messages/<int:thread_id>", methods=["POST"])
def api_thread_message_post(thread_id):
    data = request.get_json(silent=True) or {}
    sender_name = (data.get("sender_name") or "").strip()
    sender_role = (data.get("sender_role") or "").strip()
    message = (data.get("message") or "").strip()

    if not sender_name or not message:
        return jsonify({"error": "Name and message are required."}), 400

    message_id = db.add_redistribution_message(
        thread_id, sender_name, sender_role, message
    )
    if not message_id:
        return jsonify({"error": "Thread not found."}), 404
    return jsonify({"id": message_id, "success": True})


if __name__ == "__main__":
    db.init_db()
    app.run(debug=True, port=5001)
