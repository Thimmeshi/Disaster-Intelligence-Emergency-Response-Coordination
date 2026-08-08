// Wires up the three model forms (flood / fire / severity) to their
// respective /api/predict/* endpoints and renders the live result panel.

function bandFromScore(score) {
  if (score >= 80) return "critical";
  if (score >= 55) return "high";
  if (score >= 30) return "medium";
  return "low";
}
const BAND_LABEL = { low: "Low Risk", medium: "Medium Risk", high: "High Risk", critical: "Critical Risk" };
const BAND_COLOR = { low: "var(--sig-safe)", medium: "var(--sig-warn)", high: "var(--sig-high)", critical: "var(--sig-crit)" };
const SEVERITY_COLOR = { Low: "var(--sig-safe)", Medium: "var(--sig-warn)", High: "var(--sig-high)", Critical: "var(--sig-crit)" };

// -- tab switching --
document.querySelectorAll("#modelTabs .role-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll("#modelTabs .role-tab").forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    document.querySelectorAll(".model-form").forEach(f => f.style.display = "none");
    document.getElementById(tab.dataset.model + "Form").style.display = "block";
    resetResult();
  });
});

// -- live range labels --
const rangeConfig = [
  ["f_rainfall", v => `${v} mm`], ["f_river", v => `${parseFloat(v).toFixed(1)} m`],
  ["f_soil", v => `${v}%`], ["f_elev", v => `${v} m`], ["f_drain", v => `${parseFloat(v).toFixed(2)}`],
  ["fr_temp", v => `${v}°C`], ["fr_hum", v => `${v}%`], ["fr_wind", v => `${v} km/h`],
  ["fr_veg", v => v], ["fr_days", v => v],
  ["s_pop", v => v], ["s_infra", v => v], ["s_hazard", v => v], ["s_hist", v => v], ["s_dist", v => `${v} km`],
];
rangeConfig.forEach(([id, fmt]) => {
  const el = document.getElementById(id);
  const label = document.getElementById(id + "_v");
  if (el && label) el.addEventListener("input", () => label.textContent = fmt(el.value));
});

function resetResult() {
  document.getElementById("resultEmpty").style.display = "flex";
  document.getElementById("resultBody").style.display = "none";
}

function showScoreResult(label, score, category) {
  const band = bandFromScore(score);
  document.getElementById("resultEmpty").style.display = "none";
  document.getElementById("resultBody").style.display = "block";
  document.getElementById("resultLabel").textContent = label;
  document.getElementById("resultScore").textContent = score;
  document.getElementById("resultScore").style.color = BAND_COLOR[band];
  const badge = document.getElementById("resultBadge");
  badge.className = "badge " + band;
  badge.textContent = category || BAND_LABEL[band];
  document.getElementById("resultBarFill").style.width = score + "%";
  document.getElementById("resultBarFill").style.background = BAND_COLOR[band];
  document.getElementById("probBreakdown").innerHTML = "";
  document.getElementById("resourceBlock").style.display = "none";
}

// -- Flood --
document.getElementById("runFlood").addEventListener("click", async () => {
  const btn = document.getElementById("runFlood");
  btn.disabled = true; btn.textContent = "Running model…";
  try {
    const payload = {
      rainfall_mm: document.getElementById("f_rainfall").value,
      river_level_m: document.getElementById("f_river").value,
      soil_saturation: document.getElementById("f_soil").value,
      elevation_m: document.getElementById("f_elev").value,
      drainage_capacity: document.getElementById("f_drain").value,
    };
    const res = await fetch("/api/predict/flood", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await res.json();
    showScoreResult("FLOOD RISK SCORE", result.risk_score, result.risk_category);
  } finally { btn.disabled = false; btn.textContent = "Run flood prediction"; }
});

// -- Fire --
document.getElementById("runFire").addEventListener("click", async () => {
  const btn = document.getElementById("runFire");
  btn.disabled = true; btn.textContent = "Running model…";
  try {
    const payload = {
      temperature_c: document.getElementById("fr_temp").value,
      humidity_pct: document.getElementById("fr_hum").value,
      wind_speed_kmh: document.getElementById("fr_wind").value,
      vegetation_dryness: document.getElementById("fr_veg").value,
      days_since_rain: document.getElementById("fr_days").value,
    };
    const res = await fetch("/api/predict/fire", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await res.json();
    showScoreResult("FIRE RISK SCORE", result.risk_score, result.risk_category);
  } finally { btn.disabled = false; btn.textContent = "Run fire prediction"; }
});

// -- Severity + resource allocation --
document.getElementById("runSeverity").addEventListener("click", async () => {
  const btn = document.getElementById("runSeverity");
  btn.disabled = true; btn.textContent = "Running model…";
  try {
    const payload = {
      population_density: document.getElementById("s_pop").value,
      infra_vulnerability: document.getElementById("s_infra").value,
      hazard_intensity: document.getElementById("s_hazard").value,
      historical_incidents: document.getElementById("s_hist").value,
      response_distance_km: document.getElementById("s_dist").value,
      affected_population: document.getElementById("s_affected").value,
    };
    const res = await fetch("/api/predict/severity", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const result = await res.json();

    document.getElementById("resultEmpty").style.display = "none";
    document.getElementById("resultBody").style.display = "block";
    document.getElementById("resultLabel").textContent = "PREDICTED SEVERITY";
    document.getElementById("resultScore").textContent = result.severity;
    document.getElementById("resultScore").style.color = SEVERITY_COLOR[result.severity];
    const badge = document.getElementById("resultBadge");
    badge.className = "badge " + result.severity.toLowerCase();
    badge.textContent = `${result.confidence}% confidence`;
    document.getElementById("resultBarFill").style.width = result.confidence + "%";
    document.getElementById("resultBarFill").style.background = SEVERITY_COLOR[result.severity];

    document.getElementById("probBreakdown").innerHTML = `
      <div class="panel-title"><h3 style="font-size:13px;">Class Probabilities</h3></div>
      ${Object.entries(result.class_probabilities).map(([cls, pct]) => `
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:8px; font-size:12.5px;">
          <span style="width:60px; color:var(--text-1);">${cls}</span>
          <div class="progress-bar" style="flex:1;"><div style="width:${pct}%; background:${SEVERITY_COLOR[cls]};"></div></div>
          <span class="mono" style="width:44px; text-align:right; color:var(--text-2);">${pct}%</span>
        </div>`).join("")}`;

    const r = result.recommended_resources;
    document.getElementById("resourceBlock").style.display = "block";
    document.getElementById("resourceCards").innerHTML = `
      <div class="card" style="padding:14px;"><div class="card-title" style="font-size:11px;">Ambulances</div><div class="card-value" style="font-size:22px;">${r.ambulances}</div></div>
      <div class="card" style="padding:14px;"><div class="card-title" style="font-size:11px;">Rescue Teams</div><div class="card-value" style="font-size:22px;">${r.rescue_teams}</div></div>
      <div class="card" style="padding:14px;"><div class="card-title" style="font-size:11px;">Shelters</div><div class="card-value" style="font-size:22px;">${r.shelters}</div></div>
      <div class="card" style="padding:14px; grid-column: span 3;"><div class="card-title" style="font-size:11px;">Medical Kits</div><div class="card-value" style="font-size:22px;">${r.medical_kits}</div></div>`;
  } finally { btn.disabled = false; btn.textContent = "Run severity assessment"; }
});
