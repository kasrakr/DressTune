# DressTune

Local-first fashion analysis and outfit recommendation. Status: Phase 6 (wardrobe, outfit builder, profile, recommendations; training in ml/README.md).

Requires Python 3.11+ and Node 22+.

```bash
# backend (terminal 1)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# frontend (terminal 2)
npm --prefix frontend install
npm --prefix frontend run dev
```
Open http://127.0.0.1:5173.

Tests: `cd backend && python -m pytest`, `npm --prefix frontend test`, `npm --prefix frontend run build`.
After an API change: `python scripts/export_openapi.py && npm --prefix frontend run types`.

See [docs](docs/) and [third-party notices](THIRD_PARTY_NOTICES.md).
