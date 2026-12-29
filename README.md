# CampusConnect API

Flask API for browsing campus events and creating and viewing registrations stored in Supabase.

## Run locally

Use Python 3.13 or newer. From the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in `backend/.env`, then start the server:

```powershell
python app.py
```

The API will be available at `http://127.0.0.1:5000`. The server reads Render's `PORT` variable when deployed.

## API endpoints

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/events` | List events |
| GET | `/api/events/<id>` | Get an event |
| POST | `/api/registrations` | Create a registration; JSON body has `user_id` and `event_id` |
| GET | `/api/me/registrations?user_id=<uuid>` | List registrations for the supplied user ID |
| GET | `/api/events/<id>/registrations?organizer_id=<uuid>` | List attendees after the supplied organizer ID matches the event |

Example registration request:

```json
{
  "user_id": "USER-UUID",
  "event_id": "EVENT-UUID"
}
```

## Supabase setup

Create the `users`, `events`, and `registrations` tables and their foreign keys as shown in the project schema. The API expects the columns used by its endpoints, including `events.organizer_id`, `events.capacity`, and the registration `user_id` and `event_id` fields. Configure Supabase Row Level Security and grants so the publishable key can perform the intended operations. This API has no user authentication; query/body IDs are caller supplied and do not establish identity.

## Deploy to Render

The root `render.yaml` defines a Python web service with `backend/` as its service directory. Connect this repository to Render and use the Blueprint flow. Supply `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` as Render environment variables when prompted. Render builds with `pip install -r requirements.txt` and serves the Flask app with Gunicorn.

After deployment, test `https://<your-service>.onrender.com/api/events`.
