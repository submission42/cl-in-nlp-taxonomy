from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_site import build_site
from scripts.migrate_bib_to_csv import migrate
from scripts.taxonomy_pipeline import (
    acl_url,
    parse_single_bibtex_entry,
    read_csv_rows,
    render_short_citation_base,
    render_public_rows,
    split_composite_values,
    validate_dataset,
)


SAMPLE_BIB = """@string{anth = {https://aclanthology.org/}}
@inproceedings{tsvetkov-etal-2016-learning,
  title = {Learning the Curriculum with Bayesian Optimization for Task-Specific Word Representation Learning},
  author = {Tsvetkov, Yulia and Faruqui, Manaal and Ling, Wang and MacWhinney, Brian and Dyer, Chris},
  year = {2016},
  booktitle = {Proceedings of ACL 2016},
  url = anth # {P16-1013/}
}
"""

SAMPLE_CSV = """UID;Paper;Mode;Difficulty Quadrants;Difficulty Proxy;Retention Regime;Selection Monotonicity;Frontier Monotonicity;Exposure Monotonicity;Task;Year
P16-1013;tsvetkov-etal-2016-learning;global;TA-H;average word length;full-retention;✔︎;✔︎;✔︎;classification;2016
P16-1013;tsvetkov-etal-2016-learning;local;TD-M;model confidence;full-retention;✔︎;✔︎;✘;classification;2016
"""


class PipelineTests(unittest.TestCase):
    def test_read_csv_rows_rejects_malformed_width(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.csv"
            path.write_text("a;b\n1;2;3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected 2 cells, found 3"):
                read_csv_rows(path)

    def test_migration_expands_macros_and_duplicates_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            legacy_csv = tmp_path / "legacy.csv"
            legacy_bib = tmp_path / "legacy.bib"
            output_csv = tmp_path / "final.csv"
            legacy_csv.write_text(SAMPLE_CSV, encoding="utf-8")
            legacy_bib.write_text(SAMPLE_BIB, encoding="utf-8")

            warnings = migrate(legacy_csv, legacy_bib, output_csv, fetch_missing=False)

            fieldnames, rows = read_csv_rows(output_csv)
            self.assertIn("citekey", fieldnames)
            self.assertIn("bibtex", fieldnames)
            self.assertEqual(2, len(rows))
            self.assertEqual(rows[0]["citekey"], rows[1]["citekey"])
            self.assertEqual("tsvetkov-etal-2016-learning-curriculum-bayesian", rows[0]["citekey"])
            self.assertIn("https://aclanthology.org/P16-1013/", rows[0]["bibtex"])
            self.assertTrue(any("expanded citekey" in warning for warning in warnings))

    def test_validate_dataset_rejects_wrong_citekey(self) -> None:
        row = {
            "UID": "P16-1013",
            "citekey": "wrong-key",
            "bibtex": """@misc{right-key,\n  title = {Example},\n  year = {2016},\n  url = {https://aclanthology.org/P16-1013/},\n}""",
            "Mode": "global",
            "Difficulty Quadrants": "TA-H",
            "Difficulty Proxy": "proxy",
            "Retention Regime": "full-retention",
            "Selection Monotonicity": "✔︎",
            "Frontier Monotonicity": "✔︎",
            "Exposure Monotonicity": "✔︎",
            "Task": "classification",
            "Year": "2016",
        }
        errors = validate_dataset(list(row.keys()), [row])
        self.assertTrue(any("does not match embedded bibtex key" in error for error in errors))

    def test_render_public_rows_exposes_filters_and_links(self) -> None:
        row = {
            "UID": "P16-1013",
            "citekey": "tsvetkov-etal-2016-learning-curriculum-bayesian",
            "bibtex": """@inproceedings{tsvetkov-etal-2016-learning-curriculum-bayesian,\n  title = {Learning the Curriculum with Bayesian Optimization for Task-Specific Word Representation Learning},\n  author = {Tsvetkov, Yulia and Faruqui, Manaal and Ling, Wang},\n  year = {2016},\n  booktitle = {Proceedings of ACL 2016},\n  url = {https://aclanthology.org/P16-1013/},\n}""",
            "Mode": "global",
            "Difficulty Quadrants": "TA-H",
            "Difficulty Proxy": "average word length",
            "Retention Regime": "full-retention",
            "Selection Monotonicity": "✔︎",
            "Frontier Monotonicity": "✔︎",
            "Exposure Monotonicity": "✔︎",
            "Task": "classification",
            "Year": "2016",
        }
        public_rows, filters = render_public_rows([row])
        self.assertEqual(acl_url("P16-1013"), "https://aclanthology.org/P16-1013/")
        self.assertIn("classification", public_rows[0]["task"])
        self.assertIn("citation_html", public_rows[0])
        self.assertIn("@inproceedings{tsvetkov-etal-2016-learning-curriculum-bayesian", public_rows[0]["bibtex"])
        self.assertEqual(["2016"], filters["year"])
        self.assertEqual(["global"], filters["mode"])

    def test_short_citation_uses_et_al_and_suffixes(self) -> None:
        row_one = {
            "UID": "P16-1013",
            "citekey": "alpha",
            "bibtex": """@inproceedings{alpha,\n  title = {Alpha Title},\n  author = {Tsvetkov, Yulia and Faruqui, Manaal and Ling, Wang},\n  year = {2016},\n  booktitle = {ACL},\n  url = {https://aclanthology.org/P16-1013/},\n}""",
            "Mode": "global + local",
            "Difficulty Quadrants": "TA-H + TA-M",
            "Difficulty Proxy": "proxy a",
            "Retention Regime": "full-retention",
            "Selection Monotonicity": "✔︎",
            "Frontier Monotonicity": "✔︎",
            "Exposure Monotonicity": "✔︎",
            "Task": "classification",
            "Year": "2016",
        }
        row_two = dict(row_one)
        row_two["UID"] = "P16-1043"
        row_two["citekey"] = "beta"
        row_two["bibtex"] = """@inproceedings{beta,\n  title = {Beta Title},\n  author = {Tsvetkov, Yulia and Faruqui, Manaal and Ling, Wang},\n  year = {2016},\n  booktitle = {ACL},\n  url = {https://aclanthology.org/P16-1043/},\n}"""

        public_rows, filters = render_public_rows([row_two, row_one])

        self.assertEqual(
            ["Tsvetkov et al., 2016a", "Tsvetkov et al., 2016b"],
            sorted(row["citation"] for row in public_rows),
        )
        self.assertEqual(["global", "local"], filters["mode"])
        self.assertEqual(["TA-H", "TA-M"], filters["quadrant"])

    def test_duplicate_rows_for_same_article_do_not_get_extra_suffixes(self) -> None:
        row_one = {
            "UID": "2023.acl-long.104",
            "citekey": "elgaar-amiri-2023-hucurl-human-induced",
            "bibtex": """@inproceedings{elgaar-amiri-2023-hucurl-human-induced,\n  title = {HUCURL: Human-Induced Curriculum Learning for Relation Extraction},\n  author = {Elgaar, Mona and Amiri, Hadi},\n  year = {2023},\n  booktitle = {ACL},\n  url = {https://aclanthology.org/2023.acl-long.104/},\n}""",
            "Mode": "global",
            "Difficulty Quadrants": "TA-H",
            "Difficulty Proxy": "proxy a",
            "Retention Regime": "full-retention",
            "Selection Monotonicity": "✔︎",
            "Frontier Monotonicity": "✔︎",
            "Exposure Monotonicity": "✔︎",
            "Task": "classification",
            "Year": "2023",
        }
        row_two = dict(row_one)
        row_two["Mode"] = "local"
        row_two["Difficulty Quadrants"] = "TD-M"

        public_rows, _ = render_public_rows([row_one, row_two])

        self.assertEqual(
            ["Elgaar and Amiri, 2023", "Elgaar and Amiri, 2023"],
            sorted(row["citation"] for row in public_rows),
        )

    def test_short_citation_base_two_authors(self) -> None:
        entry = parse_single_bibtex_entry(
            """@article{example,\n  title = {Example},\n  author = {Smith, Jane and Doe, John},\n  year = {2024},\n}"""
        )
        self.assertEqual("Smith and Doe, 2024", render_short_citation_base(entry))

    def test_split_composite_values(self) -> None:
        self.assertEqual(["TA-H", "TA-M", "TD-H"], split_composite_values("TA-H + TA-M + TD-H"))

    def test_build_site_writes_docs_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "data.csv"
            docs_dir = tmp_path / "docs"
            config_path = tmp_path / "config.yml"
            csv_path.write_text(
                "UID;citekey;bibtex;Mode;Difficulty Quadrants;Difficulty Proxy;Retention Regime;Selection Monotonicity;Frontier Monotonicity;Exposure Monotonicity;Task;Year\n"
                "\"P16-1013\";\"tsvetkov-etal-2016-learning-curriculum-bayesian\";\"@inproceedings{tsvetkov-etal-2016-learning-curriculum-bayesian,\n  title = {Learning the Curriculum with Bayesian Optimization for Task-Specific Word Representation Learning},\n  author = {Tsvetkov, Yulia and Faruqui, Manaal and Ling, Wang},\n  year = {2016},\n  booktitle = {Proceedings of ACL 2016},\n  url = {https://aclanthology.org/P16-1013/},\n}\";\"global\";\"TA-H\";\"average word length\";\"full-retention\";\"✔︎\";\"✔︎\";\"✔︎\";\"classification\";\"2016\"\n",
                encoding="utf-8",
            )
            config_path.write_text(
                json.dumps(
                    {
                        "site": {
                            "title": "Test",
                            "subtitle": "Sub",
                            "description": "Desc",
                        },
                        "filters": {
                            "year": {"label": "Year", "multiple": False},
                            "mode": {"label": "Mode", "multiple": True},
                            "quadrant": {"label": "Quadrant", "multiple": True},
                            "retention": {"label": "Retention", "multiple": False},
                            "selection": {"label": "Selection", "multiple": False},
                            "frontier": {"label": "Frontier", "multiple": False},
                            "exposure": {"label": "Exposure", "multiple": False},
                        },
                        "tabulator_columns": [{"title": "Citation", "field": "citation_html", "formatter": "html"}],
                    }
                ),
                encoding="utf-8",
            )

            build_site(csv_path=csv_path, config_path=config_path, docs_dir=docs_dir)

            payload = json.loads((docs_dir / "table-data.json").read_text(encoding="utf-8"))
            self.assertEqual(1, len(payload["rows"]))
            self.assertTrue((docs_dir / "index.html").exists())
            self.assertTrue((docs_dir / "assets" / "site.js").exists())
            self.assertIn("Download table below as CSV", (docs_dir / "index.html").read_text(encoding="utf-8"))
            self.assertIn("filtered-taxonomy-table.csv", (docs_dir / "assets" / "site.js").read_text(encoding="utf-8"))
            self.assertIn('"bibtex"', (docs_dir / "table-data.json").read_text(encoding="utf-8"))
            self.assertIn('["bibtex", "BibTeX"]', (docs_dir / "assets" / "site.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
