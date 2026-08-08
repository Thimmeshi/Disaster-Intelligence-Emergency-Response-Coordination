document.querySelectorAll(".accept-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const id = btn.dataset.id;
    btn.disabled = true; btn.textContent = "Accepting…";
    const res = await fetch(`/api/sos/${id}/accept`, { method: "POST" });
    const data = await res.json();
    if (data.success) window.location.reload();
  });
});

document.querySelectorAll(".resolve-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const id = btn.dataset.id;
    btn.disabled = true; btn.textContent = "Resolving…";
    const res = await fetch(`/api/sos/${id}/resolve`, { method: "POST" });
    const data = await res.json();
    if (data.success) window.location.reload();
  });
});


// AI Risk button handler: fetch live weather + predictions and show modal
function createModal(contentHtml) {
  const overlay = document.createElement('div');
  overlay.className = 'ai-modal-overlay';
  const box = document.createElement('div');
  box.className = 'ai-modal-box';
  box.innerHTML = contentHtml;
  const close = document.createElement('button');
  close.textContent = 'Close'; close.className = 'btn btn-ghost ai-modal-close';
  close.addEventListener('click', () => document.body.removeChild(overlay));
  box.appendChild(close);
  overlay.appendChild(box);
  document.body.appendChild(overlay);
}

async function fetchAndShowRisk(lat, lng) {
  try {
    const url = `/api/predict/live?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lng)}`;
    const res = await fetch(url);
    if (!res.ok) {
      const err = await res.json().catch(()=>({error:res.statusText}));
      createModal(`<h3>AI Risk — Error</h3><pre>${JSON.stringify(err,null,2)}</pre>`);
      return;
    }
    const data = await res.json();
    // Build simple readable HTML
    const w = data.weather || {};
    const weatherHtml = `
      <h3>Weather — ${w.name || ''}</h3>
      <p><strong>Temp:</strong> ${w.main?.temp ?? '-'} °C · <strong>Humidity:</strong> ${w.main?.humidity ?? '-'}% · <strong>Wind:</strong> ${w.wind?.speed ? (w.wind.speed*3.6).toFixed(1) : '-'} km/h</p>
      <p><strong>Conditions:</strong> ${w.weather?.[0]?.description || '-'}</p>
    `;
    const flood = data.flood || {};
    const fire = data.fire || {};
    const sev = data.severity || {};
    const predHtml = `
      <h3>Predictions</h3>
      <div style="display:flex; gap:12px; flex-wrap:wrap;">
        <div style="flex:1 1 220px; background:#f7f7f9; padding:10px; border-radius:6px;"><strong>Flood</strong><p>Score: ${flood.risk_score ?? '-'} · ${flood.risk_category ?? '-'}</p></div>
        <div style="flex:1 1 220px; background:#f7f7f9; padding:10px; border-radius:6px;"><strong>Fire</strong><p>Score: ${fire.risk_score ?? '-'} · ${fire.risk_category ?? '-'}</p></div>
        <div style="flex:1 1 220px; background:#f7f7f9; padding:10px; border-radius:6px;"><strong>Severity</strong><p>Level: ${sev.severity ?? '-'} · Confidence: ${sev.confidence ?? '-'}%</p></div>
      </div>
    `;
    const resourcesHtml = sev.recommended_resources ? `<h4>Recommended resources</h4><pre>${JSON.stringify(sev.recommended_resources,null,2)}</pre>` : '';
    createModal(`<div>${weatherHtml}${predHtml}${resourcesHtml}</div>`);
  } catch (e) {
    createModal(`<h3>AI Risk — Error</h3><pre>${e.message || e}</pre>`);
  }
}

document.querySelectorAll('.ai-risk-btn').forEach(btn=>{
  btn.addEventListener('click', (ev)=>{
    const lat = btn.dataset.lat || btn.getAttribute('data-lat');
    const lng = btn.dataset.lng || btn.getAttribute('data-lng');
    if (!lat || !lng) { createModal('<p>Missing coordinates for this mission.</p>'); return; }
    fetchAndShowRisk(lat, lng);
  });
});
