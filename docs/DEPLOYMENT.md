# Deployment

HireFlow AI is designed to run on a single machine for demonstration. For a shared or production deployment:

1. **Secrets**: set a long random `SECRET_KEY` and change `ADMIN_PASSWORD` in `.env` before the first start. Set `AUTO_SEED_SAMPLE_DATA=false`.
2. **Database**: install a driver (for example `pip install "psycopg[binary]"`) and set `DATABASE_URL=postgresql+psycopg://user:pass@host/hireflow`. Then run `alembic upgrade head`.
3. **Backend**: run `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2` behind a reverse proxy (IIS, nginx or Caddy) that provides TLS.
4. **Frontend**: run `npm run build` and serve `frontend/dist` as static files. Proxy `/api`, including WebSocket upgrades, to the backend. Add the public origin to `CORS_ORIGINS`.
5. **Storage**: back up `backend/data/uploads`, `backend/data/outbox` and the database. Keep these directories off any public web root.

## Optional external providers
Email delivery and calendar booking are built on small provider boundaries:
- `agents/communication.py::write_eml`: delivery to the local outbox
- `agents/scheduling.py::busy_intervals`: availability from the HireFlow calendar

To add Gmail or Google Calendar, set up OAuth2 credentials in Google Cloud. Store the tokens in the `integration_accounts` table. Then add a provider that calls the Gmail `users.messages.send` and Calendar `freeBusy` and `events.insert` APIs. Keep the approval checks before these calls. Nothing in the current build contacts Google. The Settings page shows these providers as *Not connected*.
