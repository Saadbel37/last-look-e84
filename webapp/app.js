"use strict";

const byId = (id) => document.getElementById(id);
const roomLabels = {
  FREE: "Room free",
  RESERVED_WAITING: "Waiting for check-in",
  ACTIVE: "In use",
};
const releaseLabels = {
  NO_SHOW: "No check-in. Room was released automatically.",
  EARLY_FINISH: "Room was released early.",
  END_OF_SLOT: "Booking completed.",
};
const errorLabels = {
  ROOM_NOT_FREE: "The room is not free right now.",
  NO_WAITING_BOOKING: "This booking is no longer waiting for check-in.",
  INVALID_CHECKIN_TOKEN: "Invalid or expired room code.",
  INVALID_CHECKIN_METHOD: "This check-in method is not supported.",
  INVALID_CHECKIN: "Invalid check-in request.",
  NO_ACTIVE_BOOKING: "No booking is active right now.",
  NO_PREVIOUS_GROUP: "No completed booking from a previous group.",
  TICKET_ALREADY_OPEN: "A found-item report is already open.",
  TICKET_NOT_FOUND: "This ticket is no longer open.",
  CONTROLLER_UNAVAILABLE: "The room controller is not responding.",
};
const methodLabels = {
  CAPSENSE: "Confirmed on board (CAPSENSE / SW2)",
  QR_TOKEN: "Confirmed via display QR code",
  BLE_PROXIMITY: "Confirmed via BLE proximity (simulated)",
};
const controls = [
  "book", "check-in", "check-in-qr", "end", "early", "charger", "moved", "backpack",
  "pickup", "dismiss", "report", "claim", "module",
  "kiosk-book-120", "kiosk-book-30", "kiosk-tap-checkin", "kiosk-sim-qr-scan",
  "kiosk-end-early", "kiosk-leave-charger", "kiosk-report-found",
  "kiosk-dismiss", "kiosk-alert-book",
];
const cells = Array.from({ length: 64 }, () => {
  const cell = document.createElement("span");
  cell.setAttribute("aria-hidden", "true");
  byId("grid").append(cell);
  return cell;
});
const kioskCells = Array.from({ length: 64 }, () => {
  const cell = document.createElement("span");
  cell.setAttribute("aria-hidden", "true");
  byId("kiosk-desk-grid").append(cell);
  return cell;
});

let state;
let connected = false;
let busy = false;
let revision = 0;
let renderedQrToken = "";
let activeTotalSec = 1;

function isBaselineLaptopCell(index) {
  const row = Math.floor(index / 8);
  const col = index % 8;
  return (row === 1 || row === 2) && col >= 2 && col <= 4;
}

function renderQrMatrix(token) {
  if (!token || token === renderedQrToken) return;
  renderedQrToken = token;
  const payload = `LASTLOOK:2B:${token}`;
  if (window.LastLookQR) {
    window.LastLookQR.renderToSvg(byId("qr-matrix"), payload, 3);
    window.LastLookQR.renderToSvg(byId("kiosk-qr-svg"), payload, 4);
  }
  text("kiosk-qr-payload", payload);
}

function text(id, value) {
  const node = byId(id);
  if (node.textContent !== value) node.textContent = value;
}

function showError(message) {
  text("error", message);
  byId("error").hidden = !message;
}

function countdown(seconds) {
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

function parseDurationMinutes() {
  const raw = byId("duration").value.trim();
  if (!/^\d+$/.test(raw)) return null;
  const minutes = Number(raw);
  return minutes >= 1 && minutes <= 1440 ? minutes : null;
}

function formatDurationSeconds(totalSec) {
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  if (mins && secs) return `${mins} min ${secs} sec`;
  if (mins) return `${mins} min`;
  return `${secs} sec`;
}

function updateCheckinPreview() {
  const minutes = parseDurationMinutes();
  if (minutes === null) {
    text("checkin-preview", "Please enter a whole number from 1 to 1440 minutes.");
    return false;
  }
  const realGraceSec = minutes * 3; // 5% of (minutes * 60 s)
  const demoGraceSec = Math.max(1, Math.ceil((minutes * 5) / 100));
  const demo = byId("demo-speed").checked;
  text(
    "checkin-preview",
    demo
      ? `Check-in window (5%): ${formatDurationSeconds(realGraceSec)} · Demo: ${demoGraceSec} sec`
      : `Check-in window (5%): ${formatDurationSeconds(realGraceSec)}`
  );
  return true;
}

function render() {
  if (!connected || !state) {
    controls.forEach((id) => { byId(id).disabled = true; });
    text("source", "Disconnected");
    text("room-state", "Status unavailable");
    text("timer", "–:–");
    return;
  }
  const free = state.state === "FREE";
  const waiting = state.state === "RESERVED_WAITING";
  const active = state.state === "ACTIVE";
  const camera = state.camera_hw_detected;
  const ticket = state.peer_lost_ticket;
  const acknowledge = ["POSSIBLE_ITEM", "UNCERTAIN_CHANGE", "SENSOR_UNCERTAIN"].includes(state.diff_status);
  const portTag = state.serial_port ? ` (${state.serial_port})` : "";
  text("source", state.transport === "uart" ? `E84 via USB${portTag} · SIM_MODE` : "Desktop demo · SIM_MODE");
  const hw = state.hardware || {};
  const setChip = (id, label, tone) => {
    const el = byId(id);
    if (!el) return;
    if (el.textContent !== label) el.textContent = label;
    el.classList.toggle("live", tone === "live");
    el.classList.toggle("warn", tone === "warn");
  };
  setChip("chip-trng", hw.trng ? "MXCRYPTO TRNG: LIVE" : "TRNG: SIM LCG", hw.trng ? "live" : "");
  setChip(
    "chip-imu",
    hw.imu ? `BMI270 IMU: ${hw.imu_mg} mg (${hw.imu_bumps} taps)` : "BMI270 IMU: SIM",
    hw.imu ? "live" : ""
  );
  setChip("chip-capsense", hw.capsense ? "CAPSENSE (0x08): LIVE" : "CAPSENSE (0x08): SIM/SW2", hw.capsense ? "live" : "");
  setChip("chip-tof", hw.tof ? "ToF (0x29): DETECTED" : "ToF (0x29): ABSENT → SIM_MODE", hw.tof ? "live" : "warn");
  setChip("chip-wdt", hw.watchdog ? "Watchdog: ARMED" : "Watchdog: OFF (SIM)", hw.watchdog ? "live" : "");
  const priv = state.privacy || {};
  setChip("chip-privacy", `Mic ${priv.mic || "OFF"} · ${priv.media_bytes_sent || 0} B media`, "live");
  text("hw-uptime", hw.on_board ? `E84 uptime ${countdown(hw.uptime_sec || 0)}` : "Desktop simulator");
  text("raw-json", JSON.stringify(state, null, 2));
  text("room-state", roomLabels[state.state]);
  text("release-note", active && state.booking_remaining_sec === 0
    ? "Booking time expired. Please check out."
    : active && methodLabels[state.checkin_method]
      ? methodLabels[state.checkin_method]
      : releaseLabels[state.last_release] || "");
  text("timer-label", waiting ? "Time left to check in" : active ? "Remaining booking time" : "Countdown");
  text("timer", free ? "–:–" : countdown(waiting ? state.grace_remaining_sec : state.booking_remaining_sec));
  const qrToken = waiting ? state.checkin_token : null;
  byId("qr-panel").hidden = !qrToken;
  if (qrToken) {
    text("qr-code", `${qrToken.slice(0, 3)} ${qrToken.slice(3)}`);
    renderQrMatrix(qrToken);
  } else {
    renderedQrToken = "";
  }
  text("mode", camera ? "Virtual camera detected · Empty-Room AI simulated"
    : "No camera module · 8×8 desk sensor simulated");
  text("module", camera ? "Disconnect virtual camera" : "Connect virtual camera");
  const notes = {
    NONE: "No check yet.",
    CLEAR: camera ? "Nothing unusual in the simulated frame." : "No notable change on the desk.",
    POSSIBLE_ITEM: state.item_location === "FLOOR" ? "Possible item left on the floor (simulated)."
      : "Check desk: highlighted zones changed.",
    UNCERTAIN_CHANGE: "Surface changed. An existing item may have been nudged.",
    SENSOR_UNCERTAIN: camera ? "No AI check: empty room is not confirmed."
      : "Sensor data missing. Please check the desk manually.",
    ACKNOWLEDGED: "Notice acknowledged.",
  };
  text("desk-note", notes[state.diff_status]);
  const changed = new Set(state.changed_zones.map(([row, col]) => row * 8 + col));
  cells.forEach((cell, index) => cell.classList.toggle("changed", changed.has(index)));
  byId("grid").setAttribute("aria-label", `Desk grid: ${changed.size} of 64 zones changed`);
  byId("grid-panel").hidden = camera;
  byId("charger").hidden = camera;
  byId("moved").hidden = camera;
  byId("backpack").hidden = !camera;
  text("ticket", ticket
    ? `Found #${String(ticket.ticket_id).padStart(4, "0")} · Floor / under table · previous slot: Booking ${ticket.previous_slot}`
    : "No open found-item report.");
  const validDuration = updateCheckinPreview();
  const qrInputValid = /^\d{6}$/.test(byId("qr-token").value.trim());

  // Sync the 4.3-inch E84 touchscreen kiosk mirror with live firmware state
  const kioskView = waiting ? "wait" : active ? "active" : acknowledge ? "alert" : "free";
  byId("kiosk-screen").dataset.view = kioskView;
  const pillMap = {
    free: "FREE",
    wait: "CHECK-IN REQUIRED",
    active: "IN USE",
    alert: "FREE · CHECK DESK",
  };
  text("kiosk-pill", pillMap[kioskView]);
  text("kiosk-privacy", camera ? "MIC OFF · 0 B MEDIA · AI OPT-IN" : "MIC OFF · NO CAMERA · 0 B MEDIA");

  const ledEl = byId("kiosk-led");
  ledEl.className = "kiosk-led" + (
    active ? " led-red" : waiting ? " led-blue" : acknowledge ? " led-amber" : ""
  );
  text("kiosk-led-label",
    active ? "RGB LED: Red (In use)"
      : waiting ? "RGB LED: Blue (Check-in)"
        : acknowledge ? "RGB LED: Amber (Check desk)"
          : "RGB LED: Green (Free)"
  );

  for (const v of ["free", "wait", "active", "alert"]) {
    byId(`kiosk-left-${v}`).hidden = kioskView !== v;
    byId(`kiosk-right-${v}`).hidden = kioskView !== v;
  }

  if (kioskView === "free") {
    text("kiosk-free-note", releaseLabels[state.last_release] || "Ready for the next campus study group.");
    byId("kiosk-free-ticket").hidden = !ticket;
    if (ticket) {
      text("kiosk-free-ticket", `Found Ticket #${String(ticket.ticket_id).padStart(4, "0")} open (Floor / Under Table)`);
    }
  } else if (kioskView === "wait") {
    if (qrToken) text("kiosk-wait-code", `${qrToken.slice(0, 3)} ${qrToken.slice(3)}`);
    const graceTotal = state.grace_total_sec || 1;
    const gracePct = Math.max(0, Math.min(100, Math.round((state.grace_remaining_sec * 100) / graceTotal)));
    byId("kiosk-grace-bar").style.width = `${gracePct}%`;
    text("kiosk-grace-text", `${state.grace_remaining_sec}s left (5% of ${state.booking_duration_min} min slot)`);
  } else if (kioskView === "active") {
    if (state.booking_remaining_sec > activeTotalSec || activeTotalSec <= 1) {
      activeTotalSec = Math.max(1, state.booking_remaining_sec);
    }
    const circ = 2 * Math.PI * 66;
    const ratio = Math.max(0, Math.min(1, state.booking_remaining_sec / activeTotalSec));
    byId("kiosk-arc-fg").style.strokeDashoffset = String(circ * (1 - ratio));
    text("kiosk-active-time", countdown(state.booking_remaining_sec));
    text("kiosk-active-method", methodLabels[state.checkin_method] || "Confirmed on board (Touch / CAPSENSE)");
    byId("kiosk-leave-charger").hidden = camera;
    byId("kiosk-report-found").hidden = !state.can_report_found;
    byId("kiosk-active-ticket").hidden = !ticket;
    if (ticket) {
      text("kiosk-active-ticket", `Peer Ticket #${String(ticket.ticket_id).padStart(4, "0")} logged (Prev Slot ${ticket.previous_slot})`);
    }
  } else if (kioskView === "alert") {
    const toneClass = state.diff_status === "UNCERTAIN_CHANGE"
      ? "k-uncert"
      : state.diff_status === "SENSOR_UNCERTAIN"
        ? "k-danger"
        : "k-item";
    kioskCells.forEach((cell, index) => {
      cell.className = changed.has(index) ? toneClass : (isBaselineLaptopCell(index) ? "k-laptop" : "");
    });
    if (state.diff_status === "UNCERTAIN_CHANGE") {
      text("kiosk-alert-title", "Desk Surface Shifted");
      text("kiosk-alert-detail", "An existing item may have been nudged. Please glance at the desk. Room stays FREE.");
    } else if (state.diff_status === "SENSOR_UNCERTAIN") {
      text("kiosk-alert-title", "Quick Visual Check");
      text("kiosk-alert-detail", "Depth sensor dropout or unverified empty room. Check desk before leaving.");
    } else {
      text("kiosk-alert-title", "Possible Item Left Behind!");
      const coords = state.changed_zones.slice(0, 4).map(([r, c]) => `[${r},${c}]`).join(", ");
      text("kiosk-alert-detail", coords
        ? `${state.changed_zones.length} new desk zone(s) >12 mm (${coords}). Room laptop ignored. Room stays FREE.`
        : "Possible floor/desk item detected. Room remains FREE for the next group.");
    }
  }
  if (!active) activeTotalSec = 1;
  text("kiosk-footer-uptime", hw.on_board
    ? `Uptime ${countdown(hw.uptime_sec || 0)} · KitProg3 UART 115200`
    : "Live 4.3\" Kiosk Mirror · Synced to C99 Firmware");

  const enabled = {
    book: free && validDuration, "check-in": waiting, "check-in-qr": waiting && qrInputValid,
    end: active, early: active, charger: active && !camera,
    moved: active && !camera, backpack: active && camera, dismiss: acknowledge,
    pickup: !active && state.diff_status === "POSSIBLE_ITEM",
    report: state.can_report_found, claim: Boolean(ticket), module: free && !ticket,
    "kiosk-book-120": free,
    "kiosk-book-30": free,
    "kiosk-tap-checkin": waiting,
    "kiosk-sim-qr-scan": waiting && Boolean(qrToken),
    "kiosk-end-early": active,
    "kiosk-leave-charger": active && !camera,
    "kiosk-report-found": active && state.can_report_found,
    "kiosk-dismiss": acknowledge,
    "kiosk-alert-book": free,
  };
  controls.forEach((id) => { byId(id).disabled = busy || !enabled[id]; });
}

async function update(command) {
  const current = revision;
  try {
    const options = command ? {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(command),
    } : {};
    options.signal = AbortSignal.timeout(4500);
    const response = await fetch(command ? "/api/command" : "/api/status", options);
    const result = await response.json();
    if (current !== revision) return;
    if (!result.ok && response.status < 500) {
      showError(errorLabels[result.error] || `Action rejected: ${result.error}`);
      return;
    }
    if (!result.ok) throw new Error(result.error);
    state = result;
    if (command || !connected) showError("");
    connected = true;
  } catch {
    if (current !== revision) return;
    connected = false;
    showError("Disconnected from room controller. Retrying automatically.");
  } finally {
    if (current === revision) render();
  }
}

async function send(command) {
  if (busy || !connected) return;
  revision++;
  busy = true;
  render();
  await update(command);
  busy = false;
  render();
}

function event(type) {
  return send({ cmd: "SIM_EVENT", type });
}

byId("duration").addEventListener("input", () => render());
byId("demo-speed").addEventListener("change", () => render());
document.querySelectorAll(".preset").forEach((button) => {
  button.addEventListener("click", () => {
    byId("duration").value = button.dataset.minutes;
    render();
  });
});
byId("book").addEventListener("click", () => {
  const minutes = parseDurationMinutes();
  if (minutes === null) return;
  send({ cmd: "BOOK", duration_min: minutes, demo_scale: byId("demo-speed").checked });
});
byId("check-in").addEventListener("click", () => {
  byId("qr-token").value = "";
  send({ cmd: "CHECKIN", method: "CAPSENSE" });
});
byId("qr-token").addEventListener("input", () => render());
byId("check-in-qr").addEventListener("click", () => {
  const token = byId("qr-token").value.trim();
  if (!/^\d{6}$/.test(token)) return;
  send({ cmd: "CHECKIN", method: "QR_TOKEN", token });
});
byId("end").addEventListener("click", () => send({ cmd: "END" }));
byId("early").addEventListener("click", () => event("EARLY_LEAVE"));
byId("charger").addEventListener("click", () => event("LEAVE_WITH_ITEM"));
byId("moved").addEventListener("click", () => event("NUDGED_LAPTOP"));
byId("backpack").addEventListener("click", () => event("FLOOR_BACKPACK"));
byId("pickup").addEventListener("click", () => event("ITEM_PICKED_UP"));
byId("dismiss").addEventListener("click", () => send({ cmd: "CAPSENSE_DISMISS" }));
byId("module").addEventListener("click", () => send({
  cmd: "HW_PLUG_CAMERA", connected: !state.camera_hw_detected,
}));
byId("report").addEventListener("click", () => send({
  cmd: "PEER_DECLARE_LOST", location: "FLOOR_UNDER_TABLE",
}));
byId("claim").addEventListener("click", () => send({
  cmd: "PEER_TICKET_CLAIMED", ticket_id: state.peer_lost_ticket.ticket_id,
}));

// 4.3-inch kiosk touch button handlers (mirrors firmware/e84_display/last_look_lvgl.c)
byId("kiosk-book-120").addEventListener("click", () => send({
  cmd: "BOOK", duration_min: 120, demo_scale: byId("demo-speed").checked,
}));
byId("kiosk-book-30").addEventListener("click", () => send({
  cmd: "BOOK", duration_min: 30, demo_scale: byId("demo-speed").checked,
}));
byId("kiosk-tap-checkin").addEventListener("click", () => {
  byId("qr-token").value = "";
  send({ cmd: "CHECKIN", method: "CAPSENSE" });
});
byId("kiosk-sim-qr-scan").addEventListener("click", () => {
  if (!state || !state.checkin_token) return;
  byId("qr-token").value = state.checkin_token;
  send({ cmd: "CHECKIN", method: "QR_TOKEN", token: state.checkin_token });
});
byId("kiosk-end-early").addEventListener("click", () => event("EARLY_LEAVE"));
byId("kiosk-leave-charger").addEventListener("click", () => event("LEAVE_WITH_ITEM"));
byId("kiosk-report-found").addEventListener("click", () => send({
  cmd: "PEER_DECLARE_LOST", location: "FLOOR_UNDER_TABLE",
}));
byId("kiosk-dismiss").addEventListener("click", () => send({ cmd: "CAPSENSE_DISMISS" }));
byId("kiosk-alert-book").addEventListener("click", () => send({
  cmd: "BOOK", duration_min: 120, demo_scale: byId("demo-speed").checked,
}));

async function poll() {
  if (!busy) await update();
  window.setTimeout(poll, 350);
}
poll();
