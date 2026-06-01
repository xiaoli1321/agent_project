# SI Overseas Backend

FastAPI backend for the overseas CGM AI Servdesk MVP.

## Run

```bash
uv sync
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Default demo account:

- Username: `christest@sibionics.com`
- Password: `password123`

The overseas CGM API is intentionally empty for now. `app/integrations/mock_cgm.py` returns fake GS1 device data so the MVP flow can run end to end.

