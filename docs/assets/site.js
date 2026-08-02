        const filterDefinitions = {"year": {"label": "Year", "multiple": false}, "mode": {"label": "Mode", "multiple": true}, "quadrant": {"label": "Quadrant", "multiple": true}, "retention": {"label": "Retention Regime", "multiple": false}, "selection": {"label": "Selection Monotonicity", "multiple": false}, "frontier": {"label": "Frontier Monotonicity", "multiple": false}, "exposure": {"label": "Exposure Monotonicity", "multiple": false}};
        const columnDefinitions = [{"title": "Citation", "field": "citation_html", "formatter": "html", "minWidth": 40}, {"title": "Year", "field": "year", "hozAlign": "center", "width": 100}, {"title": "Difficulty Evaluation", "columns": [{"title": "Mode", "field": "mode", "minWidth": 130}, {"title": "Quadrant", "field": "quadrant", "minWidth": 120}, {"title": "Proxy", "field": "proxy", "minWidth": 250}]}, {"title": "CL Scheduler", "columns": [{"title": "Retention", "field": "retention", "minWidth": 140}, {"title": "Selection", "field": "selection", "hozAlign": "center", "width": 115}, {"title": "Frontier", "field": "frontier", "hozAlign": "center", "width": 115}, {"title": "Exposure", "field": "exposure", "hozAlign": "center", "width": 115}]}, {"title": "Task", "field": "task", "minWidth": 210}];
        const chartConfig = {"quadrantOrder": ["TA-H", "TA-M", "TD-H", "TD-M", "mixed", "unspecified"], "retentionOrder": ["full-retention", "universal retention", "no retention", "no-reentrance", "unconstrained", "unspecified"], "quadrantColors": {"TA-H": "#ef4444", "TA-M": "#f97316", "TD-H": "#14b8a6", "TD-M": "#2563eb", "mixed": "#6b7280", "unspecified": "#cbd5e1"}, "retentionColors": {"full-retention": "#831843", "universal retention": "#9d174d", "no retention": "#be185d", "no-reentrance": "#db2777", "unconstrained": "#ec4899", "unspecified": "#cbd5e1"}};

        const state = {
          rows: [],
          filters: {},
          filterOptions: {},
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

        function collapseCompositeValue(value) {
          const text = String(value || "").trim();
          if (!text) {
            return "unspecified";
          }
          return text.includes(" + ") ? "mixed" : text;
        }

        function normalizeQuadrant(row) {
          return collapseCompositeValue(row.quadrant);
        }

        function normalizeRetention(row) {
          const text = String(row.retention || "").trim();
          return text || "unspecified";
        }

        function compareLabels(left, right) {
          const leftNumber = Number.parseInt(left, 10);
          const rightNumber = Number.parseInt(right, 10);
          if (!Number.isNaN(leftNumber) && !Number.isNaN(rightNumber)) {
            return leftNumber - rightNumber;
          }
          return String(left).localeCompare(String(right));
        }

        function splitTickLabel(label) {
          const wrapped = {
            "full-retention": ["full", "retention"],
            "universal retention": ["universal", "retention"],
            "no retention": ["no", "retention"],
            "no-reentrance": ["no-", "reentrance"],
          };
          return wrapped[label] || [label];
        }

        function createSvgElement(tagName, attributes = {}) {
          const element = document.createElementNS("http://www.w3.org/2000/svg", tagName);
          Object.entries(attributes).forEach(([name, value]) => {
            element.setAttribute(name, String(value));
          });
          return element;
        }

        function appendMultilineText(svg, x, y, lines, className) {
          const text = createSvgElement("text", { x, y, class: className });
          lines.forEach((line, index) => {
            const tspan = createSvgElement("tspan", { x, dy: index === 0 ? 0 : 14 });
            tspan.textContent = line;
            text.appendChild(tspan);
          });
          svg.appendChild(text);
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

        function getFilteredRows() {
          return state.rows.filter(rowMatches);
        }

        function buildStackedChartData(rows, xOrder, stackOrder, getXValue, getStackValue) {
          const labels = Array.isArray(xOrder) ? [...xOrder] : [];
          const labelSet = new Set(labels);
          const countsByLabel = new Map(
            labels.map((label) => [label, Object.fromEntries(stackOrder.map((series) => [series, 0]))])
          );
          const extras = new Set();

          rows.forEach((row) => {
            const xValue = String(getXValue(row) || "").trim();
            const stackValue = String(getStackValue(row) || "unspecified").trim() || "unspecified";
            if (!xValue) {
              return;
            }
            if (!countsByLabel.has(xValue)) {
              countsByLabel.set(xValue, Object.fromEntries(stackOrder.map((series) => [series, 0])));
              if (!labelSet.has(xValue)) {
                extras.add(xValue);
              }
            }
            const bucket = countsByLabel.get(xValue);
            if (bucket && stackOrder.includes(stackValue)) {
              bucket[stackValue] += 1;
            }
          });

          const orderedLabels = [...labels, ...Array.from(extras).sort(compareLabels)];
          return orderedLabels.map((label) => {
            const counts = countsByLabel.get(label) || Object.fromEntries(stackOrder.map((series) => [series, 0]));
            const total = stackOrder.reduce((sum, series) => sum + (counts[series] || 0), 0);
            return { label, counts, total };
          });
        }

        function buildLegend(seriesOrder, colors, data) {
          const totals = Object.fromEntries(seriesOrder.map((series) => [series, 0]));
          data.forEach((item) => {
            seriesOrder.forEach((series) => {
              totals[series] += item.counts[series] || 0;
            });
          });

          const legend = document.createElement("div");
          legend.className = "chart-legend";
          seriesOrder
            .filter((series) => totals[series] > 0)
            .forEach((series) => {
              const item = document.createElement("span");
              item.className = "legend-item";

              const swatch = document.createElement("span");
              swatch.className = "legend-swatch";
              swatch.style.backgroundColor = colors[series];

              const label = document.createElement("span");
              label.textContent = series;

              item.appendChild(swatch);
              item.appendChild(label);
              legend.appendChild(item);
            });
          return legend;
        }

        function renderStackedChart(containerId, options, rows) {
          const container = document.getElementById(containerId);
          if (!container) {
            return;
          }

          container.innerHTML = "";
          const data = buildStackedChartData(
            rows,
            options.xOrder,
            options.stackOrder,
            options.getXValue,
            options.getStackValue,
          );
          const maxTotal = Math.max(...data.map((item) => item.total), 0);

          if (maxTotal === 0) {
            const empty = document.createElement("p");
            empty.className = "chart-empty";
            empty.textContent = "No rows match the current filters.";
            container.appendChild(empty);
            return;
          }

          // Match the SVG viewport to its card so each chart has a useful, consistent height.
          const width = Math.max(300, Math.round(container.getBoundingClientRect().width || 320));
          const height = 232;
          const margin = { top: 18, right: 12, bottom: 58, left: 34 };
          const plotWidth = width - margin.left - margin.right;
          const plotHeight = height - margin.top - margin.bottom;
          const step = plotWidth / Math.max(data.length, 1);
          const barWidth = Math.min(48, step * 0.62);
          const tickCount = Math.min(4, maxTotal);
          const svg = createSvgElement("svg", {
            width,
            height,
            viewBox: `0 0 ${width} ${height}`,
            class: "chart-svg",
            role: "img",
            "aria-label": options.ariaLabel,
          });

          for (let tick = 0; tick <= tickCount; tick += 1) {
            const value = Math.round((maxTotal * tick) / Math.max(tickCount, 1));
            const y = margin.top + plotHeight - (value / maxTotal) * plotHeight;
            svg.appendChild(createSvgElement("line", {
              x1: margin.left,
              x2: width - margin.right,
              y1: y,
              y2: y,
              class: "chart-grid-line",
            }));

            const label = createSvgElement("text", {
              x: margin.left - 8,
              y: y + 4,
              class: "chart-axis-label chart-axis-label-y",
            });
            label.textContent = String(value);
            svg.appendChild(label);
          }

          svg.appendChild(createSvgElement("line", {
            x1: margin.left,
            x2: margin.left,
            y1: margin.top,
            y2: margin.top + plotHeight,
            class: "chart-axis-line",
          }));
          svg.appendChild(createSvgElement("line", {
            x1: margin.left,
            x2: width - margin.right,
            y1: margin.top + plotHeight,
            y2: margin.top + plotHeight,
            class: "chart-axis-line",
          }));

          data.forEach((item, index) => {
            const barX = margin.left + (index + 0.5) * step - barWidth / 2;
            let cumulative = 0;

            options.stackOrder.forEach((series) => {
              const value = item.counts[series] || 0;
              if (value === 0) {
                return;
              }
              const segmentHeight = (value / maxTotal) * plotHeight;
              const y = margin.top + plotHeight - ((cumulative + value) / maxTotal) * plotHeight;
              svg.appendChild(createSvgElement("rect", {
                x: barX,
                y,
                width: barWidth,
                height: segmentHeight,
                rx: 3,
                fill: options.colors[series],
                class: "chart-bar-segment",
              }));
              cumulative += value;
            });

            if (item.total > 0) {
              const totalLabel = createSvgElement("text", {
                x: barX + barWidth / 2,
                y: margin.top + plotHeight - (item.total / maxTotal) * plotHeight - 8,
                class: "chart-total-label",
              });
              totalLabel.textContent = String(item.total);
              svg.appendChild(totalLabel);
            }

            const labelStride = data.length > 16 ? 4 : data.length > 10 ? 2 : 1;
            if (index === 0 || index === data.length - 1 || index % labelStride === 0) {
              appendMultilineText(
                svg,
                barX + barWidth / 2,
                margin.top + plotHeight + 20,
                splitTickLabel(item.label),
                "chart-axis-label chart-axis-label-x",
              );
            }
          });

          container.appendChild(svg);
          container.appendChild(buildLegend(options.stackOrder, options.colors, data));
        }

        function renderCharts(rows) {
          const yearOrder = (state.filterOptions.year || []).slice().sort(compareLabels);
          renderStackedChart("chart-quadrants-by-retention", {
            xOrder: chartConfig.retentionOrder,
            stackOrder: chartConfig.quadrantOrder,
            colors: chartConfig.quadrantColors,
            getXValue: (row) => normalizeRetention(row),
            getStackValue: (row) => normalizeQuadrant(row),
            ariaLabel: "Stacked bar chart showing difficulty quadrants across retention regimes",
          }, rows);
          renderStackedChart("chart-quadrants-by-year", {
            xOrder: yearOrder,
            stackOrder: chartConfig.quadrantOrder,
            colors: chartConfig.quadrantColors,
            getXValue: (row) => String(row.year || "").trim(),
            getStackValue: (row) => normalizeQuadrant(row),
            ariaLabel: "Stacked bar chart showing difficulty quadrants over publication years",
          }, rows);
          renderStackedChart("chart-retention-by-year", {
            xOrder: yearOrder,
            stackOrder: chartConfig.retentionOrder,
            colors: chartConfig.retentionColors,
            getXValue: (row) => String(row.year || "").trim(),
            getStackValue: (row) => normalizeRetention(row),
            ariaLabel: "Stacked bar chart showing retention regimes over publication years",
          }, rows);
        }

        function applyFilters() {
          const filtered = getFilteredRows();
          window.taxonomyTable.replaceData(filtered);
          renderCharts(filtered);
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
  state.filterOptions = payload.filters || {};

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
  renderCharts(state.rows);
}

        main().catch((error) => {
          console.error(error);
          const root = document.getElementById("taxonomy-table");
          root.innerHTML = "<p>Unable to load table data.</p>";
        });
