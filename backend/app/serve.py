from pathlib import Path

from app.hosted import hosted

app = hosted(Path(__file__).resolve().parents[2] / "frontend/dist")
