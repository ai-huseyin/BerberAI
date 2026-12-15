"""Export the deterministic OpenAPI 3.1 contract from FastAPI."""

from __future__ import annotations

import json
from pathlib import Path

from app.main import create_app


def build_openapi_document() -> str:
    """Return deterministic formatted OpenAPI JSON string."""
    app = create_app()
    schema = app.openapi()
    return json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    """Write the OpenAPI contract to docs/architecture/openapi.json."""
    repo_root = Path(__file__).resolve().parents[2]
    target = repo_root / "docs" / "architecture" / "openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build_openapi_document(), encoding="utf-8")
    print(f"Exported OpenAPI schema to {target}")


if __name__ == "__main__":
    main()
