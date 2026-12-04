"""Write contracts/report.schema.json from the engine's Report schema. Run: .venv/bin/python scripts/export_report_schema.py"""

from pathlib import Path

from ghostproof.engine.schema_export import report_schema_text

OUT = Path(__file__).resolve().parent.parent / "contracts" / "report.schema.json"

if __name__ == "__main__":
    OUT.write_text(report_schema_text(), encoding="utf-8")
    print(f"wrote {OUT}")
