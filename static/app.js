(() => {
  const STATUS_FLOW = {
    Created: "In Transit",
    "In Transit": "Out for Delivery",
    "Out for Delivery": "Delivered",
  };

  const STATUS_CLASSES = {
    Created: "status-created",
    "In Transit": "status-in-transit",
    "Out for Delivery": "status-out-for-delivery",
    Delivered: "status-delivered",
    Delayed: "status-delayed",
  };

  const state = {
    status: "All",
    query: "",
    shipments: [],
  };

  const els = {
    healthBadge: document.getElementById("health-badge"),
    healthText: document.getElementById("health-text"),
    metaVersion: document.getElementById("meta-version"),
    metaHostname: document.getElementById("meta-hostname"),
    kpiTotal: document.getElementById("kpi-total"),
    kpiActive: document.getElementById("kpi-active"),
    kpiDelivered: document.getElementById("kpi-delivered"),
    kpiDelayed: document.getElementById("kpi-delayed"),
    searchInput: document.getElementById("search-input"),
    filterChips: document.getElementById("filter-chips"),
    tbody: document.getElementById("shipments-tbody"),
    modal: document.getElementById("shipment-modal"),
    modalTitle: document.getElementById("modal-title"),
    form: document.getElementById("shipment-form"),
    formError: document.getElementById("form-error"),
    fieldId: document.getElementById("field-id"),
    fieldTracking: document.getElementById("field-tracking"),
    fieldWeight: document.getElementById("field-weight"),
    fieldSender: document.getElementById("field-sender"),
    fieldRecipient: document.getElementById("field-recipient"),
    fieldOrigin: document.getElementById("field-origin"),
    fieldDestination: document.getElementById("field-destination"),
    fieldStatus: document.getElementById("field-status"),
    fieldLocation: document.getElementById("field-location"),
    fieldNotes: document.getElementById("field-notes"),
    openCreateBtn: document.getElementById("open-create-btn"),
    closeModalBtn: document.getElementById("close-modal-btn"),
    cancelModalBtn: document.getElementById("cancel-modal-btn"),
    toastContainer: document.getElementById("toast-container"),
  };

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, isError = false) {
    const toast = document.createElement("div");
    toast.className = isError ? "toast toast-error" : "toast";
    toast.textContent = message;
    els.toastContainer.appendChild(toast);
    setTimeout(() => toast.remove(), 3500);
  }

  function formatDate(isoString) {
    if (!isoString) return "—";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return "—";
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function renderProgressBar(status) {
    if (status === "Delayed") {
      return `
        <div class="progress-track" title="Delayed">
          <span class="progress-step delayed"></span>
          <span class="progress-step delayed"></span>
          <span class="progress-step"></span>
          <span class="progress-step"></span>
        </div>
      `;
    }
    const order = ["Created", "In Transit", "Out for Delivery", "Delivered"];
    const stepIndex = order.indexOf(status);
    const activeCount = stepIndex >= 0 ? stepIndex + 1 : 1;
    const stepClass = status === "Delivered" ? "delivered" : "done";

    return `
      <div class="progress-track" title="${escapeHtml(status)}">
        ${order
          .map(
            (_, idx) =>
              `<span class="progress-step ${idx < activeCount ? stepClass : ""}"></span>`
          )
          .join("")}
      </div>
    `;
  }

  async function loadHealth() {
    try {
      const res = await fetch("/health");
      const data = await res.json();
      els.metaVersion.textContent = data.version || "1.0";
      els.metaHostname.textContent = data.hostname || "local";

      if (res.ok && data.status === "ok") {
        els.healthBadge.className = "health-badge health-ok";
        els.healthText.textContent = "API & DB Connected";
      } else {
        els.healthBadge.className = "health-badge health-error";
        els.healthText.textContent = "DB Disconnected";
      }
    } catch {
      els.healthBadge.className = "health-badge health-error";
      els.healthText.textContent = "Health Check Failed";
    }
  }

  function updateKpis(counts) {
    const total = counts.total || 0;
    const active =
      (counts.Created || 0) +
      (counts["In Transit"] || 0) +
      (counts["Out for Delivery"] || 0);
    els.kpiTotal.textContent = total;
    els.kpiActive.textContent = active;
    els.kpiDelivered.textContent = counts.Delivered || 0;
    els.kpiDelayed.textContent = counts.Delayed || 0;
  }

  function renderShipments(shipments) {
    if (!shipments.length) {
      els.tbody.innerHTML = `
        <tr>
          <td colspan="8" class="empty-state">
            No matching parcels found. Click <strong>+ New Shipment</strong> to add one.
          </td>
        </tr>
      `;
      return;
    }

    els.tbody.innerHTML = shipments
      .map((s) => {
        const nextStatus = STATUS_FLOW[s.status];
        const statusCls = STATUS_CLASSES[s.status] || "status-created";
        const notesHtml = s.notes
          ? `<div class="notes-sub">${escapeHtml(s.notes)}</div>`
          : "";

        return `
          <tr>
            <td>
              <span class="tracking-code">${escapeHtml(s.tracking_number)}</span>
            </td>
            <td>
              <div class="route-main">
                ${escapeHtml(s.origin_city)}
                <span class="route-arrow">&rarr;</span>
                ${escapeHtml(s.destination_city)}
              </div>
              ${renderProgressBar(s.status)}
            </td>
            <td>
              <div class="party-primary">${escapeHtml(s.recipient_name)}</div>
              <div class="party-secondary">From: ${escapeHtml(s.sender_name)}</div>
            </td>
            <td>
              <div>${escapeHtml(s.current_location)}</div>
              ${notesHtml}
            </td>
            <td>${Number(s.weight_kg).toFixed(2)} kg</td>
            <td>
              <span class="status-pill ${statusCls}">${escapeHtml(s.status)}</span>
            </td>
            <td>${escapeHtml(formatDate(s.updated_at))}</td>
            <td class="text-right">
              <div class="actions-group">
                ${
                  nextStatus
                    ? `<button type="button" class="btn btn-sm btn-advance" data-action="advance" data-id="${s.id}" data-next="${escapeHtml(nextStatus)}">&rarr; ${escapeHtml(nextStatus)}</button>`
                    : ""
                }
                <button type="button" class="btn btn-sm btn-secondary" data-action="edit" data-id="${s.id}">Edit</button>
                <button type="button" class="btn btn-sm btn-danger-outline" data-action="delete" data-id="${s.id}">Delete</button>
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  async function loadShipments() {
    const params = new URLSearchParams();
    if (state.status !== "All") params.set("status", state.status);
    if (state.query) params.set("q", state.query);

    const qs = params.toString();
    const url = qs ? `/api/shipments?${qs}` : "/api/shipments";

    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error("Failed to load shipments");
      const data = await res.json();
      state.shipments = data.shipments || [];
      updateKpis(data.counts || {});
      renderShipments(state.shipments);
    } catch (err) {
      showToast(err.message || "Error loading shipments", true);
    }
  }

  function openModal(shipment = null) {
    els.formError.classList.add("hidden");
    els.formError.textContent = "";

    if (shipment) {
      els.modalTitle.textContent = `Edit Shipment ${shipment.tracking_number}`;
      els.fieldId.value = shipment.id;
      els.fieldTracking.value = shipment.tracking_number;
      els.fieldWeight.value = shipment.weight_kg;
      els.fieldSender.value = shipment.sender_name;
      els.fieldRecipient.value = shipment.recipient_name;
      els.fieldOrigin.value = shipment.origin_city;
      els.fieldDestination.value = shipment.destination_city;
      els.fieldStatus.value = shipment.status;
      els.fieldLocation.value = shipment.current_location;
      els.fieldNotes.value = shipment.notes || "";
    } else {
      els.modalTitle.textContent = "New Shipment";
      els.form.reset();
      els.fieldId.value = "";
      els.fieldStatus.value = "Created";
    }

    els.modal.classList.remove("hidden");
    els.fieldSender.focus();
  }

  function closeModal() {
    els.modal.classList.add("hidden");
  }

  async function handleFormSubmit(event) {
    event.preventDefault();
    els.formError.classList.add("hidden");

    const id = els.fieldId.value.trim();
    const payload = {
      sender_name: els.fieldSender.value.trim(),
      recipient_name: els.fieldRecipient.value.trim(),
      origin_city: els.fieldOrigin.value.trim(),
      destination_city: els.fieldDestination.value.trim(),
      weight_kg: Number(els.fieldWeight.value),
      status: els.fieldStatus.value,
      notes: els.fieldNotes.value.trim(),
    };

    const tracking = els.fieldTracking.value.trim();
    if (tracking || id) {
      payload.tracking_number = tracking;
    }

    const location = els.fieldLocation.value.trim();
    if (location || id) {
      payload.current_location = location;
    }

    const endpoint = id ? `/api/shipments/${id}` : "/api/shipments";
    const method = id ? "PUT" : "POST";

    try {
      const res = await fetch(endpoint, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const result = await res.json();

      if (!res.ok) {
        els.formError.textContent = result.error || "Could not save shipment.";
        els.formError.classList.remove("hidden");
        return;
      }

      closeModal();
      showToast(id ? `Updated ${result.tracking_number}` : `Created ${result.tracking_number}`);
      await loadShipments();
    } catch {
      els.formError.textContent = "Network error while saving shipment.";
      els.formError.classList.remove("hidden");
    }
  }

  async function advanceShipment(id, nextStatus) {
    const current = state.shipments.find((item) => item.id === id);
    const body = { status: nextStatus };
    if (current && nextStatus === "Delivered") {
      body.current_location = `${current.destination_city} — Delivered`;
    }

    try {
      const res = await fetch(`/api/shipments/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const result = await res.json();
      if (!res.ok) throw new Error(result.error || "Failed to update status");
      showToast(`${result.tracking_number} -> ${result.status}`);
      await loadShipments();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function deleteShipment(id) {
    const target = state.shipments.find((item) => item.id === id);
    const label = target ? target.tracking_number : `#${id}`;
    if (!window.confirm(`Delete shipment ${label}?`)) return;

    try {
      const res = await fetch(`/api/shipments/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error("Failed to delete shipment");
      showToast(`Deleted ${label}`);
      await loadShipments();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // Event Listeners
  els.healthBadge.addEventListener("click", () => {
    loadHealth();
    showToast("Health probe refreshed");
  });

  els.openCreateBtn.addEventListener("click", () => openModal(null));
  els.closeModalBtn.addEventListener("click", closeModal);
  els.cancelModalBtn.addEventListener("click", closeModal);
  els.modal.addEventListener("click", (e) => {
    if (e.target === els.modal) closeModal();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !els.modal.classList.contains("hidden")) {
      closeModal();
    }
  });

  els.form.addEventListener("submit", handleFormSubmit);

  els.filterChips.addEventListener("click", (e) => {
    const chip = e.target.closest(".chip");
    if (!chip) return;
    els.filterChips.querySelectorAll(".chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    state.status = chip.dataset.status || "All";
    loadShipments();
  });

  let searchTimer = null;
  els.searchInput.addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.query = e.target.value.trim();
      loadShipments();
    }, 220);
  });

  els.tbody.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-action]");
    if (!btn) return;
    const id = Number(btn.dataset.id);
    const action = btn.dataset.action;

    if (action === "advance") {
      advanceShipment(id, btn.dataset.next);
    } else if (action === "edit") {
      const shipment = state.shipments.find((item) => item.id === id);
      if (shipment) openModal(shipment);
    } else if (action === "delete") {
      deleteShipment(id);
    }
  });

  loadHealth();
  loadShipments();
})();
