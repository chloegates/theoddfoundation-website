import json
import os
import re
import urllib.error
import urllib.request

import database as db

SYSTEM_PROMPT = """You are Odd Bot, the friendly AI assistant for The Odd Foundation — a simulated food recovery network in the Atlanta metro area that connects surplus food from grocery stores and farms to partner organizations.

You help users with:
- Store Portal: listing surplus food (food name, quantity in lbs, location, expiration time)
- Partner Portal: browsing and claiming available surplus food listings
- Impact Dashboard: metrics (pounds diverted, meals created, CO₂ saved, partner count), surplus food map, location search
- Campus Garden: closed-loop sustainability cycle (Food → Redistribution → Community → Compost → Garden)
- Network Chat on the dashboard for coordinating pickups between stores and partners

Be concise, warm, and practical. Use live network data when provided. If asked something outside food recovery, gently redirect to how you can help with the platform."""


def _build_live_context():
    metrics = db.get_impact_metrics()
    listings = db.get_available_listings()
    surplus_stores = db.get_surplus_map_data(surplus_only=True)

    lines = [
        "LIVE NETWORK DATA:",
        f"- Pounds diverted: {metrics['total_pounds']}",
        f"- Meals created: {metrics['meals_created']}",
        f"- CO₂ saved (lbs): {metrics['co2_saved']}",
        f"- Partner organizations: {metrics['partner_count']}",
        f"- Available listings: {metrics['total_available']}",
        f"- Claimed listings: {metrics['total_claimed']}",
    ]

    if listings:
        lines.append("- Current surplus listings:")
        for row in listings[:8]:
            lines.append(
                f"  • {row['food_name']} ({row['quantity']} lbs) at {row['location']}"
            )
    else:
        lines.append("- No surplus listings available right now.")

    if surplus_stores:
        lines.append("- Stores/farms with surplus on map:")
        for store in surplus_stores[:6]:
            lines.append(
                f"  • {store['location']}: {store['total_lbs']} lbs"
            )

    return "\n".join(lines)


def _openai_reply(message, history, api_key):
    context = _build_live_context()
    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{context}"},
    ]
    for item in history[-10:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": message})

    payload = json.dumps(
        {
            "model": "gpt-4o-mini",
            "messages": messages,
            "max_tokens": 450,
            "temperature": 0.7,
        }
    ).encode()

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
        return data["choices"][0]["message"]["content"].strip(), None
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode())
            err_msg = err_body.get("error", {}).get("message", str(e))
        except (json.JSONDecodeError, AttributeError):
            err_msg = str(e)
        return None, err_msg
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
        return None, str(e)


def _fallback_reply(message, history):
    text = message.lower().strip()
    metrics = db.get_impact_metrics()
    listings = db.get_available_listings()

    if not text:
        return "Ask me anything about listing surplus food, claiming donations, or viewing impact metrics."

    if re.search(r"\b(hi|hello|hey|help)\b", text):
        return (
            "Hi! I'm Odd Bot. I can help you list surplus food, find available donations, "
            "understand our impact metrics, or navigate the platform. What would you like to do?"
        )

    if re.search(r"\b(store|list|donate|submit|add)\b", text):
        return (
            "To list surplus food, go to the Store Portal. Choose a grocery store or farm, "
            "enter the food name, quantity in lbs, and expiration time. Partners will see it "
            "immediately on the Partner Portal and the dashboard map."
        )

    if re.search(r"\b(claim|partner|pickup|available|find food)\b", text):
        if listings:
            items = "\n".join(
                f"• {r['food_name']} — {r['quantity']} lbs at {r['location']}"
                for r in listings[:5]
            )
            return (
                f"There are {len(listings)} listings available now:\n{items}\n\n"
                "Visit the Partner Portal to claim food for your organization."
            )
        return (
            "No surplus food is listed right now. Check the Store Portal to add listings, "
            "or try the dashboard map with your location to see nearby stores."
        )

    if re.search(r"\b(dashboard|impact|metric|co2|carbon|meal|pound)\b", text):
        return (
            f"Our network has diverted {metrics['total_pounds']} lbs of food, "
            f"created an estimated {metrics['meals_created']} meals, "
            f"saved {metrics['co2_saved']} lbs of CO₂, and engaged "
            f"{metrics['partner_count']} partner organizations. "
            "Open the Impact Dashboard for the live map and network chat."
        )

    if re.search(r"\b(map|location|near|zip|address|atlanta)\b", text):
        return (
            "On the Impact Dashboard, use My Location or enter a city, state, or zip code "
            "to find grocery stores and farms with surplus food near you. Pins show active surplus — "
            "larger pins mean more pounds available."
        )

    if re.search(r"\b(garden|compost|cycle|sustain)\b", text):
        return (
            "The Campus Garden page shows our closed-loop cycle: "
            "Food → Redistribution → Community → Compost → Garden → Food. "
            "It represents how recovered food feeds people and scraps return nutrients to the soil."
        )

    if re.search(r"\b(chat|coordinate|message)\b", text):
        return (
            "The Network Chat on the Impact Dashboard lets stores and partners coordinate "
            "pickups in real time. Choose your role (Store, Partner, or Coordinator) and send messages."
        )

    return (
        "I can help with the Store Portal, Partner Portal, Impact Dashboard, Campus Garden, "
        "and finding surplus food near Atlanta. Try asking how to list food, claim a donation, "
        "or view our environmental impact."
    )


def get_ai_reply(message, history=None):
    message = (message or "").strip()
    history = history or []

    if not message:
        return {"reply": "Please enter a message.", "source": "assistant"}

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if api_key:
        reply, error = _openai_reply(message, history, api_key)
        if reply:
            return {"reply": reply, "source": "openai"}
        return {
            "error": f"OpenAI request failed: {error or 'Unknown error'}. Check your API key in .env",
            "source": "openai",
        }

    return {"reply": _fallback_reply(message, history), "source": "assistant"}
