"use strict";

const form = document.querySelector("#analysis-form");
const statusLine = document.querySelector("#status");
const runButton = document.querySelector("#run-button");
const results = document.querySelector("#results");
const thresholdMode = document.querySelector("#threshold-mode");
const methodSelect = document.querySelector("#method-select");
let latestReport = null;

const descriptions = {
  absolute: "Absolute RMSE measures per-pixel magnitude across selected bands in source units.",
  relative: "Relative difference reduces dependence on absolute radiometric magnitude; interpret carefully around low signal values.",
  cosine: "Spectral angle measures direction change between multi-band vectors and is expressed in radians.",
  robust: "Median/MAD scoring standardizes band-wise differences against the spatial majority. Broad scene-wide changes can be attenuated.",
  ensemble: "A weighted ensemble combines 99th-percentile-normalized absolute, relative and cosine metrics. Weights must be non-negative and sum to more than zero.",
  index: "Index mode calculates the absolute difference of a normalized two-band index. Map band roles for your sensor and product before running."
};

function formatNumber(value, digits) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: digits === undefined ? 2 : digits });
}
function setStatus(message, kind) {
  statusLine.textContent = message;
  statusLine.dataset.kind = kind || "";
}
function bindFile(inputId, labelId, fallback) {
  const input = document.getElementById(inputId);
  input.addEventListener("change", function () {
    const file = input.files && input.files[0];
    document.getElementById(labelId).textContent = file ? file.name : fallback;
  });
}
bindFile("before-file", "before-name", "Select earlier image");
bindFile("after-file", "after-name", "Select later image");
bindFile("aoi-mask-file", "aoi-name", "No AOI mask selected. Scene NoData and AOI are combined.");

function updateControls() {
  const fixed = thresholdMode.value === "fixed";
  const quantile = thresholdMode.value === "quantile";
  document.getElementById("threshold-wrap").classList.toggle("hidden", !fixed);
  document.getElementById("quantile-wrap").classList.toggle("hidden", !quantile);
  form.elements.threshold.required = fixed;

  const method = methodSelect.value;
  const isIndex = method === "index";
  const isEnsemble = method === "ensemble";
  document.getElementById("index-wrap").classList.toggle("hidden", !isIndex);
  document.getElementById("index-bands-wrap").classList.toggle("hidden", !isIndex);
  document.getElementById("ensemble-wrap").classList.toggle("hidden", !isEnsemble);
  form.elements.index_bands.required = isIndex;
  form.elements.index_bands.disabled = !isIndex;
  form.elements.spectral_index.disabled = !isIndex;
  form.elements.selected_bands.disabled = isIndex;
  document.getElementById("selected-bands-wrap").classList.toggle("hidden", isIndex);
  form.elements.ensemble_weights.disabled = !isEnsemble;
  document.getElementById("method-note").textContent = descriptions[method];
}
thresholdMode.addEventListener("change", updateControls);
methodSelect.addEventListener("change", updateControls);
updateControls();

form.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!form.reportValidity()) return;
  runButton.disabled = true;
  runButton.querySelector("span").textContent = "ANALYZING...";
  results.classList.add("hidden");
  setStatus("Validating scene grids, masks and advanced metric configuration.");
  try {
    const formData = new FormData(form);
    const aoiInput = document.getElementById("aoi-mask-file");
    if (!aoiInput.files || aoiInput.files.length === 0) formData.delete("aoi_mask_file");
    const response = await fetch("/api/analyze", { method: "POST", body: formData });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Analysis request failed.");
    latestReport = payload.report;
    renderResults(payload);
    setStatus("Analysis complete. Region diagnostics and evidence previews are ready.", "success");
  } catch (error) {
    setStatus(error.message || "Unable to complete analysis.", "error");
  } finally {
    runButton.disabled = false;
    runButton.querySelector("span").textContent = "RUN CHANGE ANALYSIS";
  }
});

function renderResults(payload) {
  const report = payload.report;
  const metrics = report.metrics;
  document.getElementById("metric-pixels").textContent = formatNumber(metrics.changed_pixels, 0);
  document.getElementById("metric-percent").textContent = formatNumber(metrics.changed_percent, 3) + "%";
  document.getElementById("metric-regions").textContent = formatNumber(metrics.region_count, 0);
  document.getElementById("metric-threshold").textContent = formatNumber(metrics.effective_threshold, 5);
  document.getElementById("metric-method").textContent = report.configuration.method + " / " + report.configuration.threshold_mode;
  ["overlay", "mask", "score", "evidence"].forEach(function (key) {
    const image = document.getElementById(key + "-image");
    image.src = payload.images[key] || "";
    image.alt = key + " output preview";
  });

  const diagnostics = report.radiometric_diagnostics || {};
  const coverage = formatNumber(diagnostics.valid_coverage_percent, 2);
  document.getElementById("radiometry-note").textContent =
    "Valid coverage: " + formatNumber(diagnostics.valid_pixels, 0) + " / " +
    formatNumber(diagnostics.total_pixels, 0) + " pixels (" + coverage +
    "%). Descriptive only; this does not certify calibration or sensor comparability.";
  const radiometryBody = document.getElementById("radiometry-body");
  radiometryBody.replaceChildren();
  (diagnostics.bands || []).forEach(function (band) {
    const row = document.createElement("tr");
    const values = [
      "B" + band.band,
      formatNumber(band.before_mean, 4),
      formatNumber(band.after_mean, 4),
      formatNumber(band.mean_delta, 4),
      formatNumber(band.median_delta, 4),
      formatNumber(band.mean_absolute_delta, 4),
      formatNumber(band.p95_absolute_delta, 4),
      formatNumber(band.before_std, 4),
      formatNumber(band.after_std, 4)
    ];
    values.forEach(function (value) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    radiometryBody.append(row);
  });

  const body = document.getElementById("regions-body");
  body.replaceChildren();
  (report.regions || []).slice(0, 50).forEach(function (region) {
    const row = document.createElement("tr");
    const values = [
      "#" + region.id,
      formatNumber(region.area_pixels, 0),
      formatNumber(region.centroid_pixel.x, 1),
      formatNumber(region.centroid_pixel.y, 1),
      formatNumber(region.mean_score, 4),
      formatNumber(region.p95_score, 4),
      formatNumber(region.mean_evidence_percentile, 1),
      formatNumber(region.boundary_pixels, 0)
    ];
    values.forEach(function (value) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
  results.classList.remove("hidden");
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

document.getElementById("download-report").addEventListener("click", function () {
  if (!latestReport) return;
  const blob = new Blob([JSON.stringify(latestReport, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "scrane-change-report.json";
  anchor.click();
  window.setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
});
