import os
from uuid import UUID

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from postgrest import APIError
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

supabase_url = os.environ.get("SUPABASE_URL")
supabase_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY")
if not supabase_url or not supabase_key:
    raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set")

supabase: Client = create_client(supabase_url, supabase_key)


def valid_uuid(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def api_error(error, status=500):
    return jsonify({"error": getattr(error, "message", str(error))}), status


@app.get("/")
def index():
    return jsonify({"service": "CampusConnect API", "endpoints": [
        "GET /api/events",
        "GET /api/events/<id>",
        "POST /api/registrations",
        "GET /api/me/registrations?user_id=<uuid>",
        "GET /api/events/<id>/registrations?organizer_id=<uuid>",
    ]})


@app.get("/api/events")
def list_events():
    try:
        response = supabase.table("events").select("*").execute()
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>")
def get_event(event_id):
    event_id = valid_uuid(event_id)
    if not event_id:
        return jsonify({"error": "Invalid event id"}), 400
    try:
        response = supabase.table("events").select("*").eq("id", event_id).maybe_single().execute()
        if not response.data:
            return jsonify({"error": "Event not found"}), 404
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


@app.post("/api/registrations")
def create_registration():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    user_id = valid_uuid(payload.get("user_id"))
    event_id = valid_uuid(payload.get("event_id"))
    if not user_id or not event_id:
        return jsonify({"error": "user_id and event_id must be valid UUIDs"}), 400

    try:
        event = supabase.table("events").select("id,capacity,status").eq("id", event_id).maybe_single().execute().data
        if not event:
            return jsonify({"error": "Event not found"}), 404

        existing = supabase.table("registrations").select("id").eq("user_id", user_id).eq("event_id", event_id).limit(1).execute().data
        if existing:
            return jsonify({"error": "User is already registered for this event"}), 409

        registrations = supabase.table("registrations").select("id", count="exact").eq("event_id", event_id).execute()
        capacity = event.get("capacity")
        if capacity is not None and registrations.count is not None and registrations.count >= capacity:
            return jsonify({"error": "Event is at capacity"}), 409

        created = supabase.table("registrations").insert({"user_id": user_id, "event_id": event_id}).execute()
        return jsonify(created.data[0]), 201
    except APIError as error:
        # A concurrent duplicate may be rejected by a database unique constraint.
        message = getattr(error, "message", str(error))
        if "duplicate" in message.lower() or "unique" in message.lower():
            return jsonify({"error": "User is already registered for this event"}), 409
        return api_error(error)


@app.get("/api/me/registrations")
def my_registrations():
    # With authentication intentionally disabled, the caller supplies user_id.
    user_id = valid_uuid(request.args.get("user_id"))
    if not user_id:
        return jsonify({"error": "A valid user_id query parameter is required"}), 400
    try:
        response = (supabase.table("registrations").select("*, events(*)")
                    .eq("user_id", user_id).execute())
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


@app.get("/api/events/<event_id>/registrations")
def event_registrations(event_id):
    event_id = valid_uuid(event_id)
    organizer_id = valid_uuid(request.args.get("organizer_id"))
    if not event_id or not organizer_id:
        return jsonify({"error": "Valid event id and organizer_id query parameter are required"}), 400
    try:
        event = (supabase.table("events").select("id,organizer_id")
                 .eq("id", event_id).maybe_single().execute().data)
        if not event:
            return jsonify({"error": "Event not found"}), 404
        if event.get("organizer_id") != organizer_id:
            return jsonify({"error": "Only the event organizer can view its registrations"}), 403
        response = (supabase.table("registrations").select("*, users(id,email,role)")
                    .eq("event_id", event_id).execute())
        return jsonify(response.data)
    except APIError as error:
        return api_error(error)


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
