document.querySelectorAll(".glass[data-hid]").forEach((card) => {
  const hid = card.dataset.hid;

  // live-update the big number next to each range slider
  card.querySelectorAll('input[type="range"].hospital-input').forEach((range) => {
    range.addEventListener("input", () => {
      const valueEl = range.closest(".card").querySelector(".card-value");
      const suffix = valueEl.querySelector("span");
      valueEl.firstChild.textContent = range.value;
      if (suffix) valueEl.appendChild(suffix);
    });
  });

  card.querySelector(".save-hospital").addEventListener("click", async () => {
    const payload = {};
    card.querySelectorAll(".hospital-input").forEach((input) => {
      payload[input.dataset.field] = input.value;
    });
    const btn = card.querySelector(".save-hospital");
    const status = card.querySelector(".save-status");
    btn.disabled = true; btn.textContent = "Saving…";
    try {
      const res = await fetch(`/api/hospital/${hid}/update`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.success) {
        status.style.display = "inline";
        setTimeout(() => status.style.display = "none", 2000);
      }
    } finally {
      btn.disabled = false; btn.textContent = "Save capacity update";
    }
  });
});

document.querySelectorAll(".decline-req-btn").forEach(btn => {
  btn.addEventListener("click", async () => {
    const id = btn.dataset.id;
    btn.disabled = true;
    btn.textContent = "Declining...";
    try {
      const res = await fetch(`/api/sos/${id}/decline`, { method: "POST" });
      const data = await res.json();
      if (data.success) {
        const row = btn.closest(".item-row");
        if (row) row.style.display = "none";
      } else {
        alert("Failed to decline");
        btn.disabled = false;
        btn.textContent = "Decline";
      }
    } catch (err) {
      console.error(err);
      btn.disabled = false;
      btn.textContent = "Decline";
    }
  });
});

document.querySelectorAll(".dispatch-amb-btn").forEach(btn => {
  btn.addEventListener("click", async () => {
    const id = btn.dataset.id;
    btn.disabled = true;
    btn.textContent = "Dispatching...";
    try {
      const res = await fetch(`/api/sos/${id}/dispatch`, { method: "POST" });
      const data = await res.json();
      if (data.success) {
        alert("Ambulance dispatched successfully!");
        const row = btn.closest(".item-row");
        if (row) row.style.display = "none";
      } else {
        alert("Failed to dispatch ambulance");
        btn.disabled = false;
        btn.textContent = "🚑 Dispatch Ambulance";
      }
    } catch (err) {
      console.error(err);
      btn.disabled = false;
      btn.textContent = "🚑 Dispatch Ambulance";
    }
  });
});
