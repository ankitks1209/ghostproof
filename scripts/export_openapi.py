"""Write contracts/openapi.json from the FastAPI app. The deployed app serves no schema route (16.7).

Run: .venv/bin/python scripts/export_openapi.py
"""

from pathlib import Path

from ghostproof.backend.app import openapi_text

OUT = Path(__file__).resolve().parent.parent / "contracts" / "openapi.json"

if __name__ == "__main__":
    OUT.write_text(openapi_text(), encoding="utf-8")
    print(f"wrote {OUT}")
