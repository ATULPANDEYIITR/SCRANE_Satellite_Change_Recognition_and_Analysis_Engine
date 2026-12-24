"use strict";
const form = document.querySelector("#analysis-form");
const statusLine = document.querySelector("#status");
const runButton = document.querySelector("#run-button");
const results = document.querySelector("#results");
const mode = document.querySelector("#threshold-mode");
let latestReport = null;

function formatNumber(value, digits) {
  return Number(value).toLocaleString(undefined, { maximumFractionDigits: digits === undefined ? 2 : digits });
}
function setStatus(message, kind) {
  statusLine.textContent = message;
  statusLine.dataset.kind = kind || "";
}
function bindFile(inputId, labelId) {
  const input = document.getElementById(inputId);
  input.addEventListener("change", function () {
    const file = input.files && input.files[0];
    document.getElementById(labelId).textContent = file ? file.name : "Select a raster file";
  });
}
bindFile("before-file", "before-name");
bindFile("after-file", "after-name");

mode.addEventListener("change", function () {
  const fixed = mode.value === "fixed";
  document.getElementById("threshold-wrap").classList.toggle("hidden", !fixed);
  document.getElementById("quantile-wrap").classList.toggle("hidden", fixed || mode.value === "otsu");
  form.elements.threshold.required = fixed;
});

form.addEventListener("submit", async function (event) {
  event.preventDefault();
  if (!form.reportValidity()) return;
  runButton.disabled = true;
  runButton.querySelector("span").textContent = "ANALYZING...";
  results.classList.add("hidden");
  setStatus("Validating scenes and calculating spectral change scores.");
  try {
    const response = await fetch("/api/analyze", { method: "POST", body: new FormData(form) });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Analysis request failed.");
    latestReport = payload.report;
    renderResults(payload);
    setStatus("Analysis complete. Evidence previews and report are ready.", "success");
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
  document.getElementById("overlay-image").src = payload.images.overlay;
  document.getElementById("mask-image").src = payload.images.mask;
  const body = document.getElementById("regions-body");
  body.replaceChildren();
  (report.regions || []).slice(0, 20).forEach(function (region) {
    const row = document.createElement("tr");
    const values = [
      "#" + region.id,
      formatNumber(region.area_pixels, 0),
      formatNumber(region.centroid_pixel.x, 1),
      formatNumber(region.centroid_pixel.y, 1)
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
  URL.revokeObjectURL(url);
});
