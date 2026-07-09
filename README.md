# Curriculum Learning Taxonomy for NLP

This repository contains the data and code for an interactive browser of curriculum-learning strategies in NLP.

The website turns the annotated taxonomy table from the accompanying survey into a sortable and filterable GitHub Pages table. It is intended to make the appendix easier to explore, compare, and reuse.

## What is included?

- `data/final-table.csv`  
  The dataset. Each row corresponds to one annotated curriculum-learning strategy. Multiple rows 
  may correspond to the same paper if it proposes multiple strategies.

- `docs/`  
  The generated GitHub Pages website, including the interactive table and downloadable CSV.

- `scripts/`  
  Build and validation scripts for turning the CSV into the website.

- `config/table_config.yml`  
  Configuration for visible columns, grouped headers, filters, and table layout.

- `tests/`  
  Regression tests for parsing, validation, citation formatting, filter generation, and site output.

## Data format

The maintained CSV is self-contained. In addition to the taxonomy annotations, it includes 
citation metadata directly in the table as `citekey` and `bibtex`.

This means updates require editing only one file:

```bash
data/final-table.csv
```

## Local usage

Rebuild the website:

```bash
python3 scripts/build_site.py
```

Validate the CSV without rebuilding:

```bash
python3 scripts/build_site.py --validate-only
```

Run tests:

```bash
python3 -m unittest discover -s tests
```

Preview the site locally:

```bash
python3 -m http.server 8000 --directory docs
```

Then open:

```text
http://127.0.0.1:8000/
```

## Deployment

The site is deployed through GitHub Pages.

On pushes to `main`, the GitHub Actions workflow in `.github/workflows/build-pages.yml` validates the CSV, rebuilds the website, runs the tests, and deploys the updated version.

## Downloading the table

The website includes a CSV download button.

The exported file reflects the currently filtered table and includes citation metadata in 
`BibTeX`, so exported rows remain self-contained.

## Contributing

Contributions are welcome!

The current dataset was created from the corpus used in the accompanying survey. We especially welcome pull requests that add:

- newly published curriculum-learning work in NLP,
- relevant work from venues or sources not covered by the original corpus,
- corrections to existing annotations,
- missing citation metadata,
- improvements to the table configuration or website usability.

For data contributions, please edit:

```bash
data/final-table.csv
```

Each added row should describe one curriculum-learning strategy and include the required taxonomy fields as well as citation metadata.

Before opening a pull request, please run:

```bash
python3 scripts/build_site.py --validate-only
python3 -m unittest discover -s tests
```

If the validation passes, open a pull request with a short note explaining what was added or changed.
