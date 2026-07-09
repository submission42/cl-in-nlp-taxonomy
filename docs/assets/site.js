        const filterDefinitions = {"year": {"label": "Year", "multiple": false}, "mode": {"label": "Mode", "multiple": true}, "quadrant": {"label": "Quadrant", "multiple": true}, "retention": {"label": "Retention Regime", "multiple": false}, "selection": {"label": "Selection Monotonicity", "multiple": false}, "frontier": {"label": "Frontier Monotonicity", "multiple": false}, "exposure": {"label": "Exposure Monotonicity", "multiple": false}};
        const columnDefinitions = [{"title": "Citation", "field": "citation_html", "formatter": "html", "minWidth": 40}, {"title": "Year", "field": "year", "hozAlign": "center", "width": 100}, {"title": "Difficulty Evaluation", "columns": [{"title": "Mode", "field": "mode", "minWidth": 130}, {"title": "Quadrant", "field": "quadrant", "minWidth": 120}, {"title": "Proxy", "field": "proxy", "minWidth": 250}]}, {"title": "CL Scheduler", "columns": [{"title": "Retention", "field": "retention", "minWidth": 140}, {"title": "Selection", "field": "selection", "hozAlign": "center", "width": 115}, {"title": "Frontier", "field": "frontier", "hozAlign": "center", "width": 115}, {"title": "Exposure", "field": "exposure", "hozAlign": "center", "width": 115}]}, {"title": "Task", "field": "task", "minWidth": 210}];

        const state = {
          rows: [],
          filters: {},
          search: "",
        };
        const downloadColumns = [
          ["citation", "Citation"],
          ["citekey", "Citekey"],
          ["uid", "UID"],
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

        function normalize(value) {
          return String(value || "").toLowerCase();
        }

function createFilterControls(filters) {
  const grid = document.getElementById("filter-grid");
  Object.entries(filterDefinitions).forEach(([field, config]) => {
    const wrapper = document.createElement("div");
    wrapper.className = "filter-control";

    const title = document.createElement("span");
    title.textContent = config.label;
    wrapper.appendChild(title);

    if (config.multiple) {
      const options = document.createElement("div");
      options.className = "checkbox-filter";
      state.filters[field] = [];

      (filters[field] || []).forEach((value) => {
        const optionLabel = document.createElement("label");
        optionLabel.className = "checkbox-option";

        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.value = value;
        checkbox.dataset.field = field;
        checkbox.addEventListener("change", () => {
          const checked = Array.from(options.querySelectorAll("input:checked")).map((input) => input.value);
          state.filters[field] = checked;
          applyFilters();
        });

        const text = document.createElement("span");
        text.textContent = value;

        optionLabel.appendChild(checkbox);
        optionLabel.appendChild(text);
        options.appendChild(optionLabel);
      });

      wrapper.appendChild(options);
    } else {
      const select = document.createElement("select");
      select.dataset.field = field;

      const empty = document.createElement("option");
      empty.value = "";
      empty.textContent = "All";
      select.appendChild(empty);

      (filters[field] || []).forEach((value) => {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = value;
        select.appendChild(option);
      });

      select.addEventListener("change", (event) => {
        state.filters[field] = event.target.value;
        applyFilters();
      });

      wrapper.appendChild(select);
    }

    grid.appendChild(wrapper);
  });
}

        function rowMatches(row) {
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

          if (activeSearch && !searchable.includes(activeSearch)) {
            return false;
          }

  return Object.entries(state.filters).every(([field, expected]) => {
    if (Array.isArray(expected)) {
      if (expected.length === 0) {
        return true;
      }
      const values = Array.isArray(row[`${field}_parts`]) ? row[`${field}_parts`] : [String(row[field] || "")];
      return expected.every((item) => values.includes(item));
    }
    if (!expected) {
      return true;
    }
    return String(row[field] || "") === expected;
          });
        }

        function applyFilters() {
          const filtered = state.rows.filter(rowMatches);
          window.taxonomyTable.replaceData(filtered);
        }

        function csvEscape(value) {
          const text = String(value ?? "");
          if (text.includes(",") || text.includes("\n") || text.includes("\"")) {
            return `"${text.replace(/"/g, '""')}"`;
          }
          return text;
        }

        function downloadFilteredCsv(event) {
          event.preventDefault();
          const rows = window.taxonomyTable.getData("active");
          const header = downloadColumns.map(([, label]) => csvEscape(label)).join(",");
          const body = rows.map((row) =>
            downloadColumns.map(([field]) => csvEscape(row[field])).join(",")
          );
          const csv = [header, ...body].join("\n");
          const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
          const url = URL.createObjectURL(blob);
          const link = document.createElement("a");
          link.href = url;
          link.download = "filtered-taxonomy-table.csv";
          document.body.appendChild(link);
          link.click();
          link.remove();
          URL.revokeObjectURL(url);
        }

async function main() {
  const response = await fetch("table-data.json");
  const payload = await response.json();
  state.rows = payload.rows;

  createFilterControls(payload.filters);
  document.getElementById("global-search").addEventListener("input", (event) => {
    state.search = event.target.value;
    applyFilters();
  });
  document.getElementById("page-size").addEventListener("change", (event) => {
    const size = event.target.value === "all" ? (state.rows.length || 1) : Number.parseInt(event.target.value, 10);
    window.taxonomyTable.setPageSize(size);
  });
  document.getElementById("download-csv").addEventListener("click", downloadFilteredCsv);

  window.taxonomyTable = new Tabulator("#taxonomy-table", {
    data: state.rows,
    layout: "fitDataStretch",
    pagination: "local",
    paginationSize: state.rows.length || 1,
    movableColumns: false,
    initialSort: [{ column: "year", dir: "desc" }],
    columns: columnDefinitions,
          });
        }

        main().catch((error) => {
          console.error(error);
          const root = document.getElementById("taxonomy-table");
          root.innerHTML = "<p>Unable to load table data.</p>";
        });
