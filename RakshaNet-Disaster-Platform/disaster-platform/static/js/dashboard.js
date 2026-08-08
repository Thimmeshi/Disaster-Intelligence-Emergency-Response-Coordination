// Command center: live stats, incident chart, incident/alert lists, all
// polling the backend on an interval so the dashboard feels alive without
// needing a websocket server for this demo.

const CHART_COLORS = { flood: "#3fd0f7", fire: "#ff6b35", cyclone: "#8b7bff", landslide: "#ff9f1c", earthquake: "#ff3b5c" };

let typeChart = null;
let mapCtl = null;

function fmtNum(n) { return Number(n).toLocaleString(); }

function severityBadgeClass(score) {
  if (score >= 80) return "critical";
  if (score >= 55) return "high";
  if (score >= 30) return "medium";
  return "low";
}

async function refreshStats() {
  const res = await fetch("/api/stats");
  const s = await res.json();

  document.getElementById("statActive").textContent = s.active_disasters;
  document.getElementById("statAffected").textContent = fmtNum(s.total_affected);
  document.getElementById("statAmbulances").textContent = s.available_ambulances;
  document.getElementById("statSOS").textContent = s.pending_sos;

  const labels = Object.keys(s.by_type);
  const values = Object.values(s.by_type);
  const colors = labels.map((l) => CHART_COLORS[l] || "#8b96a8");

  if (!typeChart) {
    typeChart = new Chart(document.getElementById("typeChart"), {
      type: "doughnut",
      data: { labels: labels.map(l => l[0].toUpperCase() + l.slice(1)), datasets: [{ data: values, backgroundColor: colors, borderWidth: 0 }] },
      options: {
        plugins: { legend: { position: "bottom", labels: { color: "#aab4c8", font: { size: 11 }, padding: 12 } } },
        cutout: "68%",
      },
    });
  } else {
    typeChart.data.labels = labels.map(l => l[0].toUpperCase() + l.slice(1));
    typeChart.data.datasets[0].data = values;
    typeChart.data.datasets[0].backgroundColor = colors;
    typeChart.update();
  }

  const shelterPct = s.shelter_capacity ? Math.round(100 * s.shelter_occupancy / s.shelter_capacity) : 0;
  document.getElementById("shelterBars").innerHTML = `
    <div style="display:flex; justify-content:space-between; font-size:12.5px; color:var(--text-1); margin-bottom:6px;">
      <span>${fmtNum(s.shelter_occupancy)} occupied</span><span>${fmtNum(s.shelter_capacity)} total capacity</span>
    </div>
    <div class="progress-bar"><div style="width:${shelterPct}%; background:linear-gradient(90deg,var(--sig-safe),var(--sig-info));"></div></div>
    <div style="margin-top:6px; font-size:12px; color:var(--text-2);">${shelterPct}% network occupancy</div>`;
}

async function refreshIncidents() {
  const res = await fetch("/api/map-data");
  const data = await res.json();
  const active = data.disasters.filter(d => d.status === "active").sort((a, b) => b.severity - a.severity);

  document.getElementById("incidentCount").textContent = `${active.length} active`;
  document.getElementById("incidentList").innerHTML = active.map(d => `
    <div class="item-row spine ${severityBadgeClass(d.severity)}">
      <div class="top"><span class="title">${d.title}</span><span class="badge ${severityBadgeClass(d.severity)}">Sev ${d.severity}</span></div>
      <div class="meta">${d.district}, ${d.state} · ${d.type.toUpperCase()} · ${d.created_at}</div>
      <div class="desc">${fmtNum(d.affected_population)} people estimated affected</div>
    </div>`).join("") || `<div class="empty-state"><div class="ico">✅</div><p>No active incidents.</p></div>`;
}

async function refreshAlerts() {
  const res = await fetch("/api/alerts?limit=10");
  const alerts = await res.json();
  document.getElementById("alertList").innerHTML = alerts.map(a => `
    <div class="item-row spine ${a.level}">
      <div class="top"><span class="title" style="font-size:13px;">${a.message}</span></div>
      <div class="meta">${a.region || ""} · ${a.created_at}</div>
    </div>`).join("");
}

function tick() {
  refreshStats();
  refreshIncidents();
  refreshAlerts();
  if (mapCtl) mapCtl.refresh();
}

document.addEventListener("DOMContentLoaded", () => {
  mapCtl = initDisasterMap("map");
  tick();
  setInterval(tick, 15000);

  document.querySelectorAll(".approve-vol-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      btn.disabled = true;
      btn.textContent = "Approving...";
      try {
        const res = await fetch(`/api/volunteer/${id}/approve`, { method: "POST" });
        const data = await res.json();
        if (data.success) {
          const row = document.getElementById(`vol-${id}`);
          if (row) row.style.display = "none";
        } else {
          alert(data.error || "Failed to approve volunteer");
          btn.disabled = false;
          btn.textContent = "Approve";
        }
      } catch (err) {
        console.error(err);
        alert("An error occurred");
        btn.disabled = false;
        btn.textContent = "Approve";
      }
    });
  });

  document.querySelectorAll(".decline-vol-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      if (!confirm("Are you sure you want to decline and remove this volunteer?")) return;
      const id = btn.dataset.id;
      btn.disabled = true;
      btn.textContent = "Declining...";
      try {
        const res = await fetch(`/api/volunteer/${id}/decline`, { method: "POST" });
        const data = await res.json();
        if (data.success) {
          const row = document.getElementById(`vol-${id}`);
          if (row) row.style.display = "none";
        } else {
          alert(data.error || "Failed to decline volunteer");
          btn.disabled = false;
          btn.textContent = "Decline";
        }
      } catch (err) {
        console.error(err);
        alert("An error occurred");
        btn.disabled = false;
        btn.textContent = "Decline";
      }
    });
  });

  const addHospitalForm = document.getElementById("addHospitalForm");
  if (addHospitalForm) {
    addHospitalForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = addHospitalForm.querySelector("button");
      btn.disabled = true;
      btn.textContent = "Adding...";
      
      const payload = {
        name: document.getElementById("addHospName").value,
        city: document.getElementById("addHospCity").value,
        lat: parseFloat(document.getElementById("addHospLat").value),
        lng: parseFloat(document.getElementById("addHospLng").value),
        total_beds: parseInt(document.getElementById("addHospBeds").value),
        icu_beds: parseInt(document.getElementById("addHospIcu").value),
        ambulances: parseInt(document.getElementById("addHospAmb").value)
      };

      try {
        const res = await fetch("/api/hospital/add", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.success) {
          alert("Hospital successfully added to the network!");
          addHospitalForm.reset();
        } else {
          alert(data.error || "Failed to add hospital");
        }
      } catch (err) {
        console.error(err);
        alert("An error occurred");
      }
      
      btn.disabled = false;
      btn.textContent = "Add Hospital to Network";
    });
  }
});
