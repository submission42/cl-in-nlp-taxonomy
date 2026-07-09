from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .taxonomy_pipeline import (
        build_html_document,
        build_site_assets,
        load_table_config,
        read_csv_rows,
        render_public_rows,
        validate_dataset,
    )
except ImportError:
    from taxonomy_pipeline import (  # type: ignore
        build_html_document,
        build_site_assets,
        load_table_config,
        read_csv_rows,
        render_public_rows,
        validate_dataset,
    )


def build_site(csv_path: Path, config_path: Path, docs_dir: Path, validate_only: bool = False) -> None:
    fieldnames, rows = read_csv_rows(csv_path)
    errors = validate_dataset(fieldnames, rows)
    if errors:
        raise ValueError("\n".join(errors))

    if validate_only:
        return

    config = load_table_config(config_path)
    public_rows, filters = render_public_rows(rows)
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "assets").mkdir(parents=True, exist_ok=True)

    html_document = build_html_document(config, public_rows, filters)
    site_js, site_css = build_site_assets(config)
    payload = {"rows": public_rows, "filters": filters}

    (docs_dir / "index.html").write_text(html_document, encoding="utf-8")
    (docs_dir / "table-data.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (docs_dir / "assets" / "site.js").write_text(site_js, encoding="utf-8")
    (docs_dir / "assets" / "site.css").write_text(site_css, encoding="utf-8")
    (docs_dir / ".nojekyll").write_text("", encoding="utf-8")
    (docs_dir / "final-table.csv").write_text(csv_path.read_text(encoding="utf-8"), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and build the taxonomy site.")
    parser.add_argument("--csv", default="data/final-table.csv")
    parser.add_argument("--config", default="config/table_config.yml")
    parser.add_argument("--docs-dir", default="docs")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()

    build_site(
        csv_path=Path(args.csv),
        config_path=Path(args.config),
        docs_dir=Path(args.docs_dir),
        validate_only=args.validate_only,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
