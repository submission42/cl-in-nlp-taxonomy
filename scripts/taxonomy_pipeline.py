from __future__ import annotations

import csv
import html
import json
import re
import textwrap
import unicodedata
import urllib.request
from copy import deepcopy
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


REQUIRED_COLUMNS = [
    "UID",
    "citekey",
    "bibtex",
    "Mode",
    "Difficulty Quadrants",
    "Difficulty Proxy",
    "Retention Regime",
    "Selection Monotonicity",
    "Frontier Monotonicity",
    "Exposure Monotonicity",
    "Task",
    "Year",
]

DISPLAY_COLUMNS = [
    "UID",
    "citekey",
    "bibtex",
    "Mode",
    "Difficulty Quadrants",
    "Difficulty Proxy",
    "Retention Regime",
    "Selection Monotonicity",
    "Frontier Monotonicity",
    "Exposure Monotonicity",
    "Task",
    "Year",
]

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "by",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "its",
    "of",
    "on",
    "or",
    "the",
    "to",
    "towards",
    "using",
    "via",
    "with",
}

FIELD_ORDER = [
    "title",
    "author",
    "editor",
    "booktitle",
    "journal",
    "volume",
    "number",
    "month",
    "year",
    "address",
    "publisher",
    "url",
    "doi",
    "pages",
    "note",
    "language",
]

TITLE_TOKEN_RE = re.compile(r"[a-z0-9]+")
YEAR_RE = re.compile(r"\d{4}")


@dataclass
class BibEntry:
    entry_type: str
    key: str
    fields: dict[str, str]
    source_key: str | None = None

    def clone(self) -> "BibEntry":
        return BibEntry(
            entry_type=self.entry_type,
            key=self.key,
            fields=deepcopy(self.fields),
            source_key=self.source_key,
        )


class BibTeXParser:
    def __init__(self, text: str):
        self.text = text
        self.length = len(text)
        self.index = 0
        self.macros: dict[str, str] = {}
        self.entries: list[BibEntry] = []

    def parse(self) -> tuple[dict[str, str], list[BibEntry]]:
        while True:
            self._skip_noise()
            if self.index >= self.length:
                break
            if self.text[self.index] != "@":
                raise ValueError(f"Expected '@' at position {self.index}")
            self.index += 1
            entry_type = self._parse_identifier().lower()
            self._skip_noise()
            if self.index >= self.length or self.text[self.index] not in "{(":
                raise ValueError(f"Expected '{{' after @{entry_type}")
            opener = self.text[self.index]
            closer = "}" if opener == "{" else ")"
            self.index += 1
            self._skip_noise()

            if entry_type == "string":
                self._parse_string_entry(closer)
            elif entry_type == "comment":
                self._consume_until_close(closer)
            else:
                self._parse_regular_entry(entry_type, closer)
        return self.macros, self.entries

    def _parse_string_entry(self, closer: str) -> None:
        key = self._parse_identifier()
        self._skip_noise()
        self._expect("=")
        value = self._parse_value()
        self.macros[key] = value
        self._skip_noise()
        if self.index < self.length and self.text[self.index] == ",":
            self.index += 1
        self._skip_noise()
        self._expect(closer)

    def _parse_regular_entry(self, entry_type: str, closer: str) -> None:
        key = self._parse_entry_key()
        fields: dict[str, str] = {}
        while True:
            self._skip_noise()
            if self.index >= self.length:
                raise ValueError(f"Unexpected EOF inside @{entry_type}{{{key}}}")
            current = self.text[self.index]
            if current == closer:
                self.index += 1
                break
            if current == ",":
                self.index += 1
                continue
            field_name = self._parse_identifier().lower()
            self._skip_noise()
            self._expect("=")
            value = self._parse_value()
            fields[field_name] = value
            self._skip_noise()
            if self.index < self.length and self.text[self.index] == ",":
                self.index += 1
        self.entries.append(BibEntry(entry_type=entry_type, key=key, fields=fields, source_key=key))

    def _parse_entry_key(self) -> str:
        start = self.index
        depth = 0
        in_quotes = False
        while self.index < self.length:
            char = self.text[self.index]
            if char == '"' and (self.index == 0 or self.text[self.index - 1] != "\\"):
                in_quotes = not in_quotes
            elif not in_quotes:
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth = max(0, depth - 1)
                elif char == "," and depth == 0:
                    key = self.text[start:self.index].strip()
                    self.index += 1
                    return key
            self.index += 1
        raise ValueError("Unterminated BibTeX key")

    def _parse_value(self) -> str:
        parts: list[str] = []
        while True:
            self._skip_noise()
            if self.index >= self.length:
                raise ValueError("Unexpected EOF while parsing value")
            char = self.text[self.index]
            if char == "{":
                parts.append(self._parse_braced_value())
            elif char == '"':
                parts.append(self._parse_quoted_value())
            else:
                identifier = self._parse_identifier()
                parts.append(self.macros.get(identifier, identifier))
            self._skip_noise()
            if self.index < self.length and self.text[self.index] == "#":
                self.index += 1
                continue
            return "".join(parts).strip()

    def _parse_braced_value(self) -> str:
        self._expect("{")
        depth = 1
        chars: list[str] = []
        while self.index < self.length:
            char = self.text[self.index]
            self.index += 1
            if char == "{":
                depth += 1
                chars.append(char)
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return "".join(chars)
                chars.append(char)
            else:
                chars.append(char)
        raise ValueError("Unterminated braced value")

    def _parse_quoted_value(self) -> str:
        self._expect('"')
        chars: list[str] = []
        escaped = False
        while self.index < self.length:
            char = self.text[self.index]
            self.index += 1
            if escaped:
                chars.append(char)
                escaped = False
                continue
            if char == "\\":
                chars.append(char)
                escaped = True
                continue
            if char == '"':
                return "".join(chars)
            chars.append(char)
        raise ValueError("Unterminated quoted value")

    def _parse_identifier(self) -> str:
        start = self.index
        while self.index < self.length and re.match(r"[A-Za-z0-9_:\-./]", self.text[self.index]):
            self.index += 1
        if start == self.index:
            raise ValueError(f"Expected identifier at position {self.index}")
        return self.text[start:self.index]

    def _consume_until_close(self, closer: str) -> None:
        depth = 1
        while self.index < self.length:
            char = self.text[self.index]
            self.index += 1
            if char == closer:
                depth -= 1
                if depth == 0:
                    return
            elif char == ("{" if closer == "}" else "("):
                depth += 1
        raise ValueError("Unterminated comment entry")

    def _skip_noise(self) -> None:
        while self.index < self.length:
            char = self.text[self.index]
            if char.isspace():
                self.index += 1
                continue
            if char == "%":
                while self.index < self.length and self.text[self.index] != "\n":
                    self.index += 1
                continue
            break

    def _expect(self, token: str) -> None:
        if self.index >= self.length or self.text[self.index] != token:
            raise ValueError(f"Expected '{token}' at position {self.index}")
        self.index += 1


def parse_bibtex_document(text: str) -> tuple[dict[str, str], list[BibEntry]]:
    return BibTeXParser(text).parse()


def parse_single_bibtex_entry(text: str) -> BibEntry:
    _, entries = parse_bibtex_document(text)
    if len(entries) != 1:
        raise ValueError(f"Expected 1 BibTeX entry, found {len(entries)}")
    return entries[0]


def serialize_bibtex(entry: BibEntry) -> str:
    fields = sorted(
        entry.fields.items(),
        key=lambda item: (FIELD_ORDER.index(item[0]) if item[0] in FIELD_ORDER else len(FIELD_ORDER), item[0]),
    )
    lines = [f"@{entry.entry_type}{{{entry.key},"]
    for name, value in fields:
        lines.append(f"  {name} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def load_table_config(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv_rows(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, delimiter=";")
        all_rows = list(reader)
    if not all_rows:
        raise ValueError(f"{path} is empty")
    fieldnames = all_rows[0]
    width = len(fieldnames)
    malformed: list[str] = []
    for index, row in enumerate(all_rows[1:], start=2):
        if len(row) != width:
            malformed.append(f"Row {index}: expected {width} cells, found {len(row)}")
    if malformed:
        raise ValueError("\n".join(malformed))
    rows = [dict(zip(fieldnames, row)) for row in all_rows[1:]]
    return fieldnames, rows


def write_csv_rows(path: str | Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def slugify_text(value: str) -> str:
    normalized = strip_latex(value)
    normalized = unicodedata.normalize("NFKD", normalized)
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = re.sub(r"[^A-Za-z0-9]+", "-", normalized.lower()).strip("-")
    normalized = re.sub(r"-{2,}", "-", normalized)
    return normalized


def strip_latex(value: str) -> str:
    text = value
    text = text.replace("\\allowbreak", "")
    text = text.replace("~", " ")
    text = text.replace("\\&", "&")
    text = re.sub(r"\\[`'^\"~=\.uvHckbdtr]\{?([A-Za-z])\}?", r"\1", text)
    text = re.sub(r"\\[A-Za-z]+\*?", "", text)
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\s+", " ", text)
    return html.unescape(text).strip()


def split_authors(author_field: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"\s+and\s+", author_field) if part.strip()]
    return parts


def family_name(author: str) -> str:
    cleaned = strip_latex(author)
    if "," in cleaned:
        return cleaned.split(",", 1)[0].strip()
    tokens = cleaned.split()
    return tokens[-1] if tokens else "unknown"


def format_person(author: str) -> str:
    cleaned = strip_latex(author)
    if "," in cleaned:
        family, given = [part.strip() for part in cleaned.split(",", 1)]
        return f"{given} {family}".strip()
    return cleaned


def author_label(authors: list[str]) -> str:
    families = [strip_latex(family_name(author)) for author in authors if family_name(author)]
    if not families:
        return "Untitled"
    if len(families) == 1:
        return families[0]
    if len(families) == 2:
        return f"{families[0]} and {families[1]}"
    return f"{families[0]} et al."


def title_tokens(title: str) -> list[str]:
    normalized = slugify_text(title)
    tokens = [token for token in TITLE_TOKEN_RE.findall(normalized) if token and token not in STOPWORDS]
    return tokens or ["untitled"]


def canonical_citekey(entry: BibEntry) -> str:
    authors = split_authors(entry.fields.get("author", ""))
    families = [slugify_text(family_name(author)) for author in authors if slugify_text(family_name(author))]
    if not families:
        author_part = slugify_text(entry.fields.get("title", "")) or "entry"
    elif len(families) == 1:
        author_part = families[0]
    elif len(families) == 2:
        author_part = "-".join(families[:2])
    else:
        author_part = f"{families[0]}-etal"

    year_match = YEAR_RE.search(entry.fields.get("year", ""))
    year = year_match.group(0) if year_match else "0000"
    tokens = title_tokens(entry.fields.get("title", ""))[:3]
    return "-".join([author_part, year, *tokens])


def acl_url(uid: str) -> str:
    return f"https://aclanthology.org/{uid}/"


def render_citation(entry: BibEntry) -> str:
    authors = [format_person(author) for author in split_authors(entry.fields.get("author", ""))]
    authors_part = ", ".join(authors)
    year = strip_latex(entry.fields.get("year", "n.d."))
    title = strip_latex(entry.fields.get("title", entry.key))
    venue = strip_latex(
        entry.fields.get("booktitle")
        or entry.fields.get("journal")
        or entry.fields.get("publisher")
        or ""
    )
    pages = strip_latex(entry.fields.get("pages", ""))

    parts: list[str] = []
    if authors_part:
        parts.append(f"{authors_part} ({year}).")
    elif year:
        parts.append(f"({year}).")
    parts.append(f"{title}.")
    if venue:
        parts.append(venue + ".")
    if pages:
        parts.append(f"pp. {pages}.")
    return " ".join(part for part in parts if part).strip()


def render_short_citation_base(entry: BibEntry) -> str:
    authors = split_authors(entry.fields.get("author", ""))
    year = strip_latex(entry.fields.get("year", "n.d."))
    return f"{author_label(authors)}, {year}"


def suffix_for_index(index: int) -> str:
    letters = ""
    current = index
    while True:
        current, remainder = divmod(current, 26)
        letters = chr(ord("a") + remainder) + letters
        if current == 0:
            break
        current -= 1
    return letters


def split_composite_values(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"\s*\+\s*", value) if part.strip()]


def validate_dataset(fieldnames: list[str], rows: list[dict[str, str]]) -> list[str]:
    errors: list[str] = []
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
    if missing_columns:
        errors.append("Missing required columns: " + ", ".join(missing_columns))
    for index, row in enumerate(rows, start=2):
        for column in REQUIRED_COLUMNS:
            if column in row and not (row.get(column) or "").strip():
                errors.append(f"Row {index}: required column '{column}' is empty")
        bibtex = (row.get("bibtex") or "").strip()
        citekey = (row.get("citekey") or "").strip()
        if not bibtex:
            continue
        try:
            entry = parse_single_bibtex_entry(bibtex)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Row {index}: invalid bibtex ({exc})")
            continue
        if citekey and entry.key != citekey:
            errors.append(
                f"Row {index}: citekey '{citekey}' does not match embedded bibtex key '{entry.key}'"
            )
    return errors


def normalize_entry(entry: BibEntry, uid: str, target_key: str | None = None) -> BibEntry:
    clone = entry.clone()
    clone.key = target_key or clone.key
    clone.source_key = entry.key
    if "url" not in clone.fields or not clone.fields["url"].strip():
        clone.fields["url"] = acl_url(uid)
    clone.fields = {name: value.strip() for name, value in clone.fields.items() if value.strip()}
    return clone


def placeholder_entry(uid: str, citekey: str, year: str) -> BibEntry:
    return BibEntry(
        entry_type="misc",
        key=citekey,
        fields={
            "title": f"Metadata pending for {citekey}",
            "year": year,
            "url": acl_url(uid),
            "note": "Auto-generated placeholder because legacy bibliography metadata was unavailable.",
        },
        source_key=citekey,
    )


def fetch_acl_bibtex(uid: str) -> BibEntry:
    url = f"https://aclanthology.org/{uid}.bib"
    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310
        text = response.read().decode("utf-8")
    entry = parse_single_bibtex_entry(text)
    return normalize_entry(entry, uid)


def make_self_contained_row(
    legacy_row: dict[str, str],
    entry: BibEntry,
) -> dict[str, str]:
    row = {key: value for key, value in legacy_row.items() if key != "Paper"}
    row["citekey"] = entry.key
    row["bibtex"] = serialize_bibtex(entry)
    return {column: row.get(column, "") for column in DISPLAY_COLUMNS}


def render_public_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], dict[str, list[str]]]:
    prepared_rows: list[dict[str, Any]] = []
    filter_values = {
        "year": set(),
        "mode": set(),
        "quadrant": set(),
        "retention": set(),
        "selection": set(),
        "frontier": set(),
        "exposure": set(),
    }
    citation_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in rows:
        entry = parse_single_bibtex_entry(row["bibtex"])
        full_citation = render_citation(entry)
        short_base = render_short_citation_base(entry)
        public_row = {
            "full_citation": full_citation,
            "short_citation_base": short_base,
            "bibtex": row["bibtex"],
            "year": row["Year"],
            "mode": row["Mode"],
            "mode_parts": split_composite_values(row["Mode"]),
            "quadrant": row["Difficulty Quadrants"],
            "quadrant_parts": split_composite_values(row["Difficulty Quadrants"]),
            "proxy": row["Difficulty Proxy"],
            "retention": row["Retention Regime"],
            "selection": row["Selection Monotonicity"],
            "frontier": row["Frontier Monotonicity"],
            "exposure": row["Exposure Monotonicity"],
            "task": row["Task"],
            "uid": row["UID"],
            "citekey": row["citekey"],
            "title": strip_latex(entry.fields.get("title", entry.key)),
        }
        prepared_rows.append(public_row)
        citation_groups[short_base].append(public_row)
        row_filters = {
            "year": row["Year"],
            "retention": row["Retention Regime"],
            "selection": row["Selection Monotonicity"],
            "frontier": row["Frontier Monotonicity"],
            "exposure": row["Exposure Monotonicity"],
        }
        for mode in split_composite_values(row["Mode"]):
            filter_values["mode"].add(mode)
        for quadrant in split_composite_values(row["Difficulty Quadrants"]):
            filter_values["quadrant"].add(quadrant)
        for name, value in row_filters.items():
            if value:
                filter_values[name].add(value)

    for group in citation_groups.values():
        article_order: list[str] = []
        for item in sorted(group, key=lambda item: (item["title"].lower(), item["citekey"], item["uid"])):
            if item["citekey"] not in article_order:
                article_order.append(item["citekey"])
        suffix_by_article = {}
        if len(article_order) > 1:
            suffix_by_article = {
                citekey: suffix_for_index(index) for index, citekey in enumerate(article_order)
            }

        for item in group:
            suffix = suffix_by_article.get(item["citekey"], "")
            short_citation = f"{item['short_citation_base']}{suffix}"
            item["citation"] = short_citation
            item["citation_html"] = (
                f'<a href="{html.escape(acl_url(item["uid"]))}" target="_blank" rel="noreferrer" '
                f'title="{html.escape(item["full_citation"])}">{html.escape(short_citation)}</a>'
            )

    public_rows = []
    for item in prepared_rows:
        public_rows.append(
            {
                "citation": item["citation"],
                "citation_html": item["citation_html"],
                "full_citation": item["full_citation"],
                "bibtex": item["bibtex"],
                "year": item["year"],
                "mode": item["mode"],
                "mode_parts": item["mode_parts"],
                "quadrant": item["quadrant"],
                "quadrant_parts": item["quadrant_parts"],
                "proxy": item["proxy"],
                "retention": item["retention"],
                "selection": item["selection"],
                "frontier": item["frontier"],
                "exposure": item["exposure"],
                "task": item["task"],
                "uid": item["uid"],
                "citekey": item["citekey"],
            }
        )

    serialized_filters = {name: sorted(values) for name, values in filter_values.items()}
    return public_rows, serialized_filters


def build_html_document(config: dict[str, Any], public_rows: list[dict[str, str]], filters: dict[str, list[str]]) -> str:
    title = config["site"]["title"]
    subtitle = config["site"]["subtitle"]
    description = config["site"]["description"]
    filters_json = json.dumps(filters, ensure_ascii=False)
    rows_count = len(public_rows)
    unique_articles = len({row["citekey"] for row in public_rows})
    return textwrap.dedent(
        f"""\
        <!doctype html>
        <html lang="en">
          <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>{html.escape(title)}</title>
            <meta name="description" content="{html.escape(description)}">
            <link rel="stylesheet" href="assets/vendor/tabulator/tabulator.min.css">
            <link rel="stylesheet" href="assets/site.css">
          </head>
          <body>
            <main class="page-shell">
              <section class="hero">
                <p class="eyebrow">{html.escape(subtitle)}</p>
                <h1>{html.escape(title)}</h1>
                <p class="lede">{html.escape(description)}</p>
                <div class="meta-row">
                  <span>{rows_count} annotated strategies from {unique_articles} research articles</span>
                  <a href="#" id="download-csv">Download table below as CSV</a>
                </div>
              </section>

              <section class="controls-panel">
                <label class="search-control">
                  <span>Search</span>
                  <input id="global-search" type="search" placeholder="Search citations, tasks, modes, or proxies">
                </label>
                <label class="page-size-control">
                  <span>Rows per page</span>
                  <select id="page-size">
                    <option value="20">20</option>
                    <option value="50">50</option>
                    <option value="100">100</option>
                    <option value="all" selected>All</option>
                  </select>
                </label>
                <div class="filter-grid" id="filter-grid"></div>
              </section>

              <section class="table-panel">
                <div id="taxonomy-table"></div>
              </section>
            </main>

            <script>
              window.TAXONOMY_FILTERS = {filters_json};
            </script>
            <script src="assets/vendor/tabulator/tabulator.min.js"></script>
            <script src="assets/site.js"></script>
          </body>
        </html>
        """
    )


def build_site_assets(config: dict[str, Any]) -> tuple[str, str]:
    label_map = json.dumps(config["filters"], ensure_ascii=False)
    column_definitions = json.dumps(config["tabulator_columns"], ensure_ascii=False)
    site_js = textwrap.dedent(
        f"""\
        const filterDefinitions = {label_map};
        const columnDefinitions = {column_definitions};

        const state = {{
          rows: [],
          filters: {{}},
          search: "",
        }};
        const downloadColumns = [
          ["citation", "Citation"],
          ["year", "Year"],
          ["mode", "Mode"],
          ["quadrant", "Quadrant"],
          ["proxy", "Proxy"],
          ["retention", "Retention Regime"],
          ["selection", "Selection Monotonicity"],
          ["frontier", "Frontier Monotonicity"],
          ["exposure", "Exposure Monotonicity"],
          ["task", "Task"],
          ["bibtex", "BibTeX"],
        ];

        function normalize(value) {{
          return String(value || "").toLowerCase();
        }}

function createFilterControls(filters) {{
  const grid = document.getElementById("filter-grid");
  Object.entries(filterDefinitions).forEach(([field, config]) => {{
    const wrapper = document.createElement("div");
    wrapper.className = "filter-control";

    const title = document.createElement("span");
    title.textContent = config.label;
    wrapper.appendChild(title);

    if (config.multiple) {{
      const options = document.createElement("div");
      options.className = "checkbox-filter";
      state.filters[field] = [];

      (filters[field] || []).forEach((value) => {{
        const optionLabel = document.createElement("label");
        optionLabel.className = "checkbox-option";

        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.value = value;
        checkbox.dataset.field = field;
        checkbox.addEventListener("change", () => {{
          const checked = Array.from(options.querySelectorAll("input:checked")).map((input) => input.value);
          state.filters[field] = checked;
          applyFilters();
        }});

        const text = document.createElement("span");
        text.textContent = value;

        optionLabel.appendChild(checkbox);
        optionLabel.appendChild(text);
        options.appendChild(optionLabel);
      }});

      wrapper.appendChild(options);
    }} else {{
      const select = document.createElement("select");
      select.dataset.field = field;

      const empty = document.createElement("option");
      empty.value = "";
      empty.textContent = "All";
      select.appendChild(empty);

      (filters[field] || []).forEach((value) => {{
        const option = document.createElement("option");
        option.value = value;
        option.textContent = value;
        select.appendChild(option);
      }});

      select.addEventListener("change", (event) => {{
        state.filters[field] = event.target.value;
        applyFilters();
      }});

      wrapper.appendChild(select);
    }}

    grid.appendChild(wrapper);
  }});
}}

        function rowMatches(row) {{
          const activeSearch = normalize(state.search);
          const searchable = [
    row.citation,
    row.full_citation,
    row.year,
    row.task,
    row.mode,
            row.quadrant,
            row.proxy,
            row.retention,
            row.selection,
            row.frontier,
            row.exposure,
            row.uid,
            row.citekey,
          ].join(" ").toLowerCase();

          if (activeSearch && !searchable.includes(activeSearch)) {{
            return false;
          }}

  return Object.entries(state.filters).every(([field, expected]) => {{
    if (Array.isArray(expected)) {{
      if (expected.length === 0) {{
        return true;
      }}
      const values = Array.isArray(row[`${{field}}_parts`]) ? row[`${{field}}_parts`] : [String(row[field] || "")];
      return expected.every((item) => values.includes(item));
    }}
    if (!expected) {{
      return true;
    }}
    return String(row[field] || "") === expected;
          }});
        }}

        function applyFilters() {{
          const filtered = state.rows.filter(rowMatches);
          window.taxonomyTable.replaceData(filtered);
        }}

        function csvEscape(value) {{
          const text = String(value ?? "");
          if (text.includes(",") || text.includes("\\n") || text.includes("\\"")) {{
            return `"${{text.replace(/"/g, '""')}}"`;
          }}
          return text;
        }}

        function downloadFilteredCsv(event) {{
          event.preventDefault();
          const rows = window.taxonomyTable.getData("active");
          const header = downloadColumns.map(([, label]) => csvEscape(label)).join(",");
          const body = rows.map((row) =>
            downloadColumns.map(([field]) => csvEscape(row[field])).join(",")
          );
          const csv = [header, ...body].join("\\n");
          const blob = new Blob([csv], {{ type: "text/csv;charset=utf-8;" }});
          const url = URL.createObjectURL(blob);
          const link = document.createElement("a");
          link.href = url;
          link.download = "filtered-taxonomy-table.csv";
          document.body.appendChild(link);
          link.click();
          link.remove();
          URL.revokeObjectURL(url);
        }}

async function main() {{
  const response = await fetch("table-data.json");
  const payload = await response.json();
  state.rows = payload.rows;

  createFilterControls(payload.filters);
  document.getElementById("global-search").addEventListener("input", (event) => {{
    state.search = event.target.value;
    applyFilters();
  }});
  document.getElementById("page-size").addEventListener("change", (event) => {{
    const size = event.target.value === "all" ? (state.rows.length || 1) : Number.parseInt(event.target.value, 10);
    window.taxonomyTable.setPageSize(size);
  }});
  document.getElementById("download-csv").addEventListener("click", downloadFilteredCsv);

  window.taxonomyTable = new Tabulator("#taxonomy-table", {{
    data: state.rows,
    layout: "fitDataStretch",
    pagination: "local",
    paginationSize: state.rows.length || 1,
    movableColumns: false,
    initialSort: [{{ column: "year", dir: "desc" }}],
    columns: columnDefinitions,
          }});
        }}

        main().catch((error) => {{
          console.error(error);
          const root = document.getElementById("taxonomy-table");
          root.innerHTML = "<p>Unable to load table data.</p>";
        }});
        """
    )
    site_css = textwrap.dedent(
        """\
        :root {
          --page-bg: #f4efe7;
          --card-bg: rgba(255, 251, 245, 0.94);
          --ink: #1c1814;
          --muted: #64584d;
          --accent: #285943;
          --accent-soft: #dceadf;
          --border: rgba(28, 24, 20, 0.12);
          --shadow: 0 18px 38px rgba(57, 45, 34, 0.12);
          --radius: 18px;
        }

        * {
          box-sizing: border-box;
        }

        body {
          margin: 0;
          font-family: Georgia, "Times New Roman", serif;
          color: var(--ink);
          background:
            radial-gradient(circle at top left, rgba(40, 89, 67, 0.12), transparent 28%),
            linear-gradient(180deg, #efe5d7 0%, var(--page-bg) 100%);
        }

        a {
          color: var(--accent);
        }

        .page-shell {
          width: min(1200px, calc(100vw - 32px));
          margin: 0 auto;
          padding: 36px 0 48px;
        }

        .hero,
        .controls-panel,
        .table-panel {
          background: var(--card-bg);
          border: 1px solid var(--border);
          border-radius: var(--radius);
          box-shadow: var(--shadow);
          backdrop-filter: blur(8px);
        }

        .hero {
          padding: 28px;
          margin-bottom: 18px;
        }

        .eyebrow {
          margin: 0 0 10px;
          text-transform: uppercase;
          letter-spacing: 0.12em;
          font-size: 0.78rem;
          color: var(--muted);
        }

        h1 {
          margin: 0;
          font-size: clamp(2rem, 4vw, 3.4rem);
          line-height: 1;
        }

        .lede {
          max-width: 70ch;
          color: var(--muted);
          font-size: 1.05rem;
          line-height: 1.6;
        }

        .meta-row {
          display: flex;
          flex-wrap: wrap;
          gap: 14px;
          align-items: center;
          color: var(--muted);
        }

        .controls-panel {
          padding: 20px;
          margin-bottom: 18px;
        }

        .search-control,
        .page-size-control,
        .filter-control {
          display: flex;
          flex-direction: column;
          gap: 8px;
          font-size: 0.92rem;
          color: var(--muted);
        }

        .search-control input,
        .page-size-control select,
        .filter-control select {
          width: 100%;
          border: 1px solid var(--border);
          border-radius: 12px;
          padding: 12px 14px;
          background: white;
          color: var(--ink);
          font: inherit;
        }

        .filter-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
          gap: 12px;
          margin-top: 16px;
        }

        .checkbox-filter {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          padding: 10px 12px;
          border: 1px solid var(--border);
          border-radius: 12px;
          background: white;
          min-height: 48px;
          align-content: flex-start;
        }

        .checkbox-option {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 4px 8px;
          border-radius: 999px;
          background: var(--accent-soft);
          color: var(--ink);
          font-size: 0.88rem;
        }

        .table-panel {
          padding: 14px;
          overflow-x: auto;
        }

        #taxonomy-table {
          overflow: hidden;
          border-radius: 14px;
          min-width: 1220px;
        }

        .tabulator {
          font-size: 0.92rem;
          border: none;
          background: transparent;
        }

        .tabulator .tabulator-header {
          border-bottom: 1px solid var(--border);
        }

        @media (max-width: 720px) {
          .page-shell {
            width: min(100vw - 16px, 1200px);
            padding-top: 16px;
          }

          .hero,
          .controls-panel,
          .table-panel {
            border-radius: 14px;
          }
        }
        """
    )
    return site_js, site_css
