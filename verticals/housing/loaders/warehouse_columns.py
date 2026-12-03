"""Write the warehouse column snapshot that tests/test_lightdash_metadata.py checks the yml against.

Reads dbt/target/catalog.json (written by `dbt docs generate`) and dbt/target/manifest.json, and
writes tests/fixtures/warehouse_columns.json: one entry per model tagged `lightdash`, with its
column names in warehouse order. `make catalog` runs both steps; the weekly refresh runs it and
fails when the snapshot differs from the committed one, so a new warehouse column that nobody
described is caught.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "dbt" / "target"
SNAPSHOT = ROOT / "tests" / "fixtures" / "warehouse_columns.json"


def lightdash_columns(manifest: dict, catalog: dict) -> dict[str, list[str]]:
    """Column names, in warehouse order, of every model tagged lightdash. Raises if one is not in the catalog."""
    wanted = {
        key: node["name"]
        for key, node in manifest["nodes"].items()
        if node["resource_type"] == "model" and "lightdash" in node.get("tags", [])
    }
    missing = sorted(name for key, name in wanted.items() if key not in catalog["nodes"])
    if missing:
        raise ValueError(f"models tagged lightdash missing from the catalog (run dbt docs generate): {missing}")
    out = {}
    for key, name in sorted(wanted.items(), key=lambda item: item[1]):
        columns = sorted(catalog["nodes"][key]["columns"].values(), key=lambda c: c["index"])
        out[name] = [c["name"].lower() for c in columns]
    return out


def main() -> None:
    manifest = json.loads((TARGET / "manifest.json").read_text())
    catalog = json.loads((TARGET / "catalog.json").read_text())
    SNAPSHOT.write_text(json.dumps(lightdash_columns(manifest, catalog), indent=2) + "\n")
    print(f"wrote {SNAPSHOT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
