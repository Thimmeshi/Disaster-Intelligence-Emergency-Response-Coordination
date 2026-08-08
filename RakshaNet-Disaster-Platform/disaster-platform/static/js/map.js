// Shared Leaflet map setup used across the command center, citizen hub, etc.
// Uses a dark basemap so it sits naturally inside the glass panels, and
// custom divIcons (colored dots + pulse ring) instead of default pins so
// markers follow the same severity color vocabulary as the rest of the UI.

const SEVERITY_COLORS = {
  low: "#2dd4a7", safe: "#2dd4a7",
  medium: "#ff9f1c", warning: "#ff9f1c",
  high: "#ff6b35",
  critical: "#ff3b5c", crit: "#ff3b5c",
  info: "#3fd0f7",
};

function severityBand(score) {
  if (score >= 80) return "critical";
  if (score >= 55) return "high";
  if (score >= 30) return "medium";
  return "low";
}

function dotIcon(color, pulse = false, glyph = "") {
  return L.divIcon({
    className: "",
    html: `
      <div style="position:relative; width:22px; height:22px; display:flex; align-items:center; justify-content:center;">
        ${pulse ? `<span style="position:absolute; inset:-6px; border-radius:50%; border:2px solid ${color}; opacity:.6; animation:pulse-ring 1.8s cubic-bezier(.2,.7,.4,1) infinite;"></span>` : ""}
        <div style="width:16px; height:16px; border-radius:50%; background:${color}; box-shadow:0 0 10px ${color}99; border:2px solid rgba(255,255,255,0.85); display:flex; align-items:center; justify-content:center; font-size:9px;">${glyph}</div>
      </div>`,
    iconSize: [22, 22],
    iconAnchor: [11, 11],
  });
}

function initDisasterMap(elementId, { center = [22.5, 79.5], zoom = 5 } = {}) {
  const map = L.map(elementId, { zoomControl: true, attributionControl: false }).setView(center, zoom);

  L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
    maxZoom: 18,
    attribution: '&copy; OpenStreetMap &copy; CARTO',
  }).addTo(map);

  const layers = {
    disasters: L.layerGroup().addTo(map),
    hospitals: L.layerGroup().addTo(map),
    shelters: L.layerGroup().addTo(map),
    sos: L.layerGroup().addTo(map),
  };

  async function refresh() {
    try {
      const res = await fetch("/api/map-data");
      const data = await res.json();

      layers.disasters.clearLayers();
      data.disasters.forEach((d) => {
        const band = severityBand(d.severity);
        const color = SEVERITY_COLORS[band];
        const marker = L.marker([d.lat, d.lng], { icon: dotIcon(color, band === "critical") });
        marker.bindPopup(`
          <b>${d.title}</b><br>${d.district}, ${d.state}<br>
          Type: ${d.type.toUpperCase()} · Severity: ${d.severity}<br>
          Affected: ${d.affected_population.toLocaleString()}`);
        marker.addTo(layers.disasters);
      });

      layers.hospitals.clearLayers();
      data.hospitals.forEach((h) => {
        const marker = L.marker([h.lat, h.lng], { icon: dotIcon(SEVERITY_COLORS.info, false, "🏥") });
        marker.bindPopup(`<b>${h.name}</b><br>${h.city}<br>Beds available: ${h.available_beds}/${h.total_beds}<br>Ambulances: ${h.ambulances_available}`);
        marker.addTo(layers.hospitals);
      });

      layers.shelters.clearLayers();
      data.shelters.forEach((s) => {
        const marker = L.marker([s.lat, s.lng], { icon: dotIcon(SEVERITY_COLORS.safe, false, "⛺") });
        marker.bindPopup(`<b>${s.name}</b><br>${s.city}<br>Occupancy: ${s.occupancy}/${s.capacity}`);
        marker.addTo(layers.shelters);
      });

      layers.sos.clearLayers();
      data.sos.forEach((s) => {
        const marker = L.marker([s.lat, s.lng], { icon: dotIcon("#ff6bd6", s.priority === "critical") });
        marker.bindPopup(`<b>${s.request_type.toUpperCase()} request</b><br>${s.name || "Citizen"} · ${s.people_count} people<br>Priority: ${s.priority}<br>${s.notes || ""}`);
        marker.addTo(layers.sos);
      });

      return data;
    } catch (e) {
      console.error("Map refresh failed", e);
    }
  }

  refresh();
  return { map, layers, refresh };
}
