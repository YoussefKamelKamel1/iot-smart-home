/**
 * Smart Home Command Center — Dashboard JS
 * Live WebSocket updates, API calls, chart rendering.
 */

const socket = io();
let sensorChart = null;

/* ---- Clock ---- */
function updateClock() {
    document.getElementById("clock").textContent =
        new Date().toLocaleTimeString("en-GB");
}
setInterval(updateClock, 1000);
updateClock();

/* ---- WebSocket ---- */
socket.on("connect", () => {
    socket.emit("request_events");
    socket.emit("request_sensor_history", { minutes: 60 });
    socket.emit("request_face_log");
    pollCloudStatus();
});

socket.on("disconnect", () => setSensorStatus(false));

socket.on("sensor_update", (data) => {
    updateDashboard(data);
    setSensorStatus(data.sensors_connected);
    setMqttStatus(data.mqtt_connected);
    document.getElementById("last-update").textContent =
        "Last update: " + (data.timestamp || new Date().toLocaleString());
});

socket.on("events_update",      (e) => renderEvents(e));
socket.on("sensor_history",     (h) => renderChart(h));
socket.on("face_log_update",    (f) => renderFaceLog(f));

/* ---- Dashboard Update ---- */
function updateDashboard(data) {
    // Door
    document.getElementById("door-dist").textContent = (data.door_dist ?? "--") + " cm";
    const doorText = document.getElementById("door-text");
    if (data.door_locked) {
        doorText.textContent = "LOCKED";
        doorText.style.color = "#f44336";
        document.getElementById("door-icon").textContent = "🔒";
    } else {
        doorText.textContent = "UNLOCKED";
        doorText.style.color = "#4caf50";
        document.getElementById("door-icon").textContent = "🔓";
    }

    // IR
    document.getElementById("ir-motion").textContent =
        data.ir_motion ? "Motion Detected" : "None";
    document.getElementById("ir-motion").style.color =
        data.ir_motion ? "#ff9800" : "#888";

    // Room
    document.getElementById("room-dist").textContent = (data.room_dist ?? "--") + " cm";
    const occ = document.getElementById("occupancy-indicator");
    if (data.room_occupied) {
        occ.className = "occupancy occupied";
        document.getElementById("occupancy-text").textContent = "Occupied";
        document.getElementById("occupancy-icon").textContent = "👤";
    } else {
        occ.className = "occupancy empty";
        document.getElementById("occupancy-text").textContent = "Empty";
        document.getElementById("occupancy-icon").textContent = "🏠";
    }

    // LEDs
    const on = data.lights_on;
    document.getElementById("led-red").className    = "led led-red"    + (on ? " on" : "");
    document.getElementById("led-green").className  = "led led-green"  + (on ? " on" : "");
    document.getElementById("led-yellow").className = "led led-yellow";

    // Light mode
    document.getElementById("light-mode").textContent =
        data.lights_auto ? "Auto" : "Manual";

    // Last alert footer
    if (data.last_face)  document.getElementById("last-alert").textContent = data.last_face;
    else if (data.last_event) document.getElementById("last-alert").textContent = data.last_event;
}

function setSensorStatus(connected) {
    const el = document.getElementById("sensors-status");
    el.textContent = connected ? "Sensors: Online" : "Sensors: Offline";
    el.className   = "badge " + (connected ? "badge-online" : "badge-offline");
}

function setMqttStatus(connected) {
    const el = document.getElementById("mqtt-status");
    el.textContent = connected ? "Cloud: Connected" : "Cloud: Offline";
    el.className   = "badge " + (connected ? "badge-online" : "badge-offline");
}

/* ---- Cloud Status Polling ---- */
function pollCloudStatus() {
    apiCall("/api/face_server_status").then((data) => {
        const badge = document.getElementById("face-svr-badge");
        const ok = data && data.available;
        badge.textContent = ok ? "Face Server: Ready" : "Face Server: Offline";
        badge.className   = "badge " + (ok ? "badge-online" : "badge-offline");

        if (data && data.cloud) {
            const c = data.cloud;
            setCloudRow("cloud-mqtt",   c.mqtt_connected,  "Connected",      "Offline");
            setCloudRow("cloud-dynamo", c.dynamodb_ready,  "Ready",          "Not configured");
            setCloudRow("cloud-s3",     c.s3_ready,        c.s3_bucket || "Ready", "Not configured");
            setCloudRow("cloud-sns",    c.sns_ready,       "Ready",          "Not configured");
            setCloudRow("cloud-tg",     c.telegram_ready,  "Ready",          "Not configured");
        }
    });
    setTimeout(pollCloudStatus, 15000);
}

function setCloudRow(id, ok, trueLabel, falseLabel) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = ok ? trueLabel : falseLabel;
    el.className   = "cloud-val " + (ok ? "ok" : "off");
}

/* ---- API helpers ---- */
async function apiCall(url, method = "GET") {
    try {
        const resp = await fetch(url, { method });
        return await resp.json();
    } catch (e) {
        return null;
    }
}

function lockDoor()          { apiCall("/api/door/lock",    "POST"); }
function unlockDoor()        { apiCall("/api/door/unlock",  "POST"); }
function toggleAutoLights()  { apiCall("/api/lights/toggle","POST"); }
function lightsOn()          { apiCall("/api/lights/on",    "POST"); }
function lightsOff()         { apiCall("/api/lights/off",   "POST"); }

function triggerFaceDetection() {
    document.getElementById("face-status").textContent = "Detecting…";
    document.getElementById("face-meta").textContent   = "";
    apiCall("/api/detect_face", "POST").then((data) => {
        if (data && data.result) {
            const name = data.result;
            const conf = data.confidence ? (data.confidence * 100).toFixed(0) : "?";
            const el   = document.getElementById("face-status");
            if (name === "no_face") {
                el.textContent      = "No face detected";
                el.style.color      = "#888";
            } else if (name === "Unknown") {
                el.textContent      = "⚠️ Unknown person";
                el.style.color      = "#f44336";
            } else {
                el.textContent      = "✅ Welcome, " + name + "!";
                el.style.color      = "#4caf50";
            }
            document.getElementById("face-meta").textContent =
                name !== "no_face" ? `Confidence: ${conf}%  |  ${new Date().toLocaleTimeString()}` : "";
        }
    });
}

function checkFaceServer() {
    apiCall("/api/face_server_status").then((data) => {
        const el = document.getElementById("face-status");
        if (data && data.available) {
            el.textContent = "Laptop server online";
            el.style.color = "#4caf50";
            document.getElementById("face-meta").textContent =
                "Known: " + (data.known_people || []).join(", ");
        } else {
            el.textContent = "Laptop server offline";
            el.style.color = "#f44336";
            document.getElementById("face-meta").textContent = "";
        }
    });
}

/* ---- Event Log ---- */
function renderEvents(events) {
    const container = document.getElementById("events-list");
    if (!events || events.length === 0) {
        container.innerHTML = '<div class="event-item">No events yet</div>';
        return;
    }
    container.innerHTML = events.map((e) => `
        <div class="event-item ev-${e.type}">
            <span class="event-time">${e.timestamp ? e.timestamp.slice(11, 19) : "--"}</span>
            <span class="event-type">${e.type}</span>
            <span class="event-desc">${e.description || ""}</span>
        </div>`).join("");
}

/* ---- Face Log ---- */
function renderFaceLog(faces) {
    const container = document.getElementById("face-log-list");
    if (!faces || faces.length === 0) {
        container.innerHTML = '<div class="face-item">No detections yet</div>';
        return;
    }
    container.innerHTML = faces.map((f) => {
        const known = f.person_name && f.person_name !== "Unknown";
        return `
        <div class="face-item ev-${known ? "FACE_KNOWN" : "FACE_UNKNOWN"}">
            <span class="event-time">${f.timestamp ? f.timestamp.slice(11, 19) : "--"}</span>
            <span class="event-type">${known ? "✅ " : "⚠️ "}${f.person_name || "Unknown"}</span>
            <span class="event-desc">${f.confidence ? "conf: " + (f.confidence * 100).toFixed(0) + "%" : ""}</span>
        </div>`;
    }).join("");
}

/* ---- Sensor Chart ---- */
function renderChart(history) {
    if (!history || history.length === 0) return;

    const labels   = history.map((h) => (h.timestamp || "").slice(11, 16));
    const doorData = history.map((h) => h.door_dist || 0);
    const roomData = history.map((h) => h.room_dist || 0);

    // Show every Nth label to avoid crowding
    const N      = Math.max(1, Math.floor(labels.length / 12));
    const sparse = labels.map((l, i) => i % N === 0 ? l : "");

    if (sensorChart) {
        sensorChart.data.labels             = sparse;
        sensorChart.data.datasets[0].data   = doorData;
        sensorChart.data.datasets[1].data   = roomData;
        sensorChart.update();
        return;
    }

    const ctx = document.getElementById("sensor-chart").getContext("2d");
    sensorChart = new Chart(ctx, {
        type: "line",
        data: {
            labels: sparse,
            datasets: [
                {
                    label: "Door Distance (cm)",
                    data: doorData,
                    borderColor: "#4da6ff",
                    backgroundColor: "rgba(77,166,255,0.08)",
                    fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2,
                },
                {
                    label: "Room Distance (cm)",
                    data: roomData,
                    borderColor: "#4caf50",
                    backgroundColor: "rgba(76,175,80,0.08)",
                    fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { labels: { color: "#e0e0e0" } } },
            scales: {
                x: { ticks: { color: "#888" }, grid: { color: "#2a2d37" } },
                y: {
                    ticks: { color: "#888" },
                    grid:  { color: "#2a2d37" },
                    title: { display: true, text: "Distance (cm)", color: "#888" },
                },
            },
        },
    });
}
