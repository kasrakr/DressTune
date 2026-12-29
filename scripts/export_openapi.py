import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from app.main import app

Path(__file__).parent.parent.joinpath("frontend/openapi.json").write_text(json.dumps(app.openapi(), indent=2) + "\n")
