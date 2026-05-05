/**
 * Smart Home Standalone - Dashboard JavaScript
 * ---------------------------------------------
 * WebSocket live updates, API calls, chart rendering, and UI logic.
 * No Arduino — sensors/actuators direct on Pi GPIO.
 */

const socket = io();
let sensorChart = null;

/* ---- Clock ---- */
function updateClock() {
    const now = new Date();
    document.getElementById("clock").textContent =
        now.toLocaleTimeString("en-GB");
}
setInterval(updateClock, 1000);
updateClock();

/* ---- WebSocket Events ---- */
socket.on("connect", () => {
    console.log("[WS] Connected");
    socket.emit("request_events");
    socket.emit("request_sensor_history", { minutes: 60 });
    socket.emit("request_face_log");
});

socket.on("disconnect", () => {
    console.log("[WS] Disconnected");
    setSensorStatus(false);
});

socket.on("sensor_update", (data) => {
    updateDashboard(data);
    setSensorStatus(data.sensors_connected);
    setMqttStatus(data.mqtt_connected);
    document.getElementById("last-update").textContent =
        "Last update: " + data.timestamp;
});

socket.on("events_update", (events) => {
    renderEvents(events);
});

socket.on("sensor_history", (history) => {
    renderChart(history);
});

socket.on("face_log_update", (faces) => {
    renderFaceLog(faces);
});

/* ---- Dashboard Update ---- */
function updateDashboard(data) {
    document.getElementById("door-dist").textContent =
        (data.door_dist || 0) + " cm";
    document.getElementById("room-dist").textContent =
        (data.room_dist || 0) + " cm";
    document.getElementById("ir-motion").textContent =
        data.ir_motion ? "Motion Detected" : "None";

    const doorText = document.getElementById("door-text");
    if (data.door_locked) {
        doorText.textContent = "Status: Locked";
        doorText.style.color = "#f44336";
    } else {
        doorText.textContent = "Status: Unlocked";
        doorText.style.color = "#4caf50";
    }

    const occEl = document.getElementById("occupancy-indicator");
    if (data.room_occupied) {
        occEl.className = "occupancy occupied";
        document.getElementById("occupancy-text").textContent = "Occupied";
    } else {
        occEl.className = "occupancy empty";
        document.getElementById("occupancy-text").textContent = "Empty";
    }

    document.getElementById("led-red").className =
        "led led-red" + (data.lights_on ? " on" : "");
    document.getElementById("led-green").className =
        "led led-green" + (data.lights_on ? " on" : "");

    if (data.last_event) {
        document.getElementById("last-alert").textContent = data.last_event;
    }
    if (data.last_face) {
        document.getElementById("last-alert").textContent = data.last_face;
    }
}

function setSensorStatus(connected) {
    const el = document.getElementById("sensors-status");
    if (connected) {
        el.textContent = "Sensors: Online";
        el.className = "badge badge-online";
    } else {
        el.textContent = "Sensors: Offline";
        el.className = "badge badge-offline";
    }
}

function setMqttStatus(connected) {
    const el = document.getElementById("mqtt-status");
    if (connected) {
        el.textContent = "Cloud: Online";
        el.className = "badge badge-online";
    } else {
        el.textContent = "Cloud: Offline";
        el.className = "badge badge-offline";
    }
}

/* ---- API Calls ---- */
async function apiCall(url, method = "GET") {
    try {
        const resp = await fetch(url, { method });
        return await resp.json();
    } catch (e) {
        console.error("API error:", e);
        return null;
    }
}

function lockDoor() {
    apiCall("/api/door/lock", "POST");
}

function unlockDoor() {
    apiCall("/api/door/unlock", "POST");
}

function toggleAutoLights() {
    apiCall("/api/lights/toggle", "POST");
}

function lightsOn() {
    apiCall("/api/lights/on", "POST");
}

function lightsOff() {
    apiCall("/api/lights/off", "POST");
}

function triggerFaceDetection() {
    apiCall("/api/detect_face", "POST");
}

function checkFaceServer() {
    apiCall("/api/face_server_status", "GET").then((data) => {
        const el = document.getElementById("face-status");
        if (data && data.available) {
            el.textContent = "Laptop server online";
            el.style.color = "#4caf50";
        } else {
            el.textContent = "Laptop server offline";
            el.style.color = "#f44336";
        }
    });
}

/* ---- Event Log Render ---- */
function renderEvents(events) {
    const container = document.getElementById("events-list");
    if (!events || events.length === 0) {
        container.innerHTML = '<div class="event-item">No events yet</div>';
        return;
    }

    container.innerHTML = events
        .map(
            (e) => `
        <div class="event-item">
            <span class="event-time">${e.timestamp}</span>
            <span class="event-type ${e.type}">${e.type}</span>
            <span class="event-desc">${e.description || ""}</span>
        </div>`
        )
        .join("");
}

/* ---- Face Log Render ---- */
function renderFaceLog(faces) {
    const container = document.getElementById("face-log-list");
    if (!faces || faces.length === 0) {
        container.innerHTML =
            '<div class="face-item">No face detections yet</div>';
        return;
    }

    container.innerHTML = faces
        .map(
            (f) => `
        <div class="face-item">
            <span class="event-time">${f.timestamp}</span>
            <span class="event-type ${f.person_name === "Unknown" ? "FACE_UNKNOWN" : "FACE_KNOWN"}">${f.person_name}</span>
            <span class="event-desc">${f.confidence ? f.confidence.toFixed(2) : ""}</span>
            ${f.snapshot_path ? `<img src="${f.snapshot_path}" width="40" height="30" style="border-radius:2px" />` : ""}
        </div>`
        )
        .join("");
}

/* ---- Snapshot Gallery ---- */
function fetchSnapshots() {
    apiCall("/api/snapshots").then((data) => {
        if (!data || data.length === 0) {
            document.getElementById("snapshot-grid").innerHTML =
                '<div class="snapshot-item">No snapshots yet</div>';
            return;
        }

        document.getElementById("snapshot-grid").innerHTML = data
            .map(
                (s) =>
                    `<img src="${s.url}" alt="${s.filename}" onclick="window.open('${s.url}')" loading="lazy">`
            )
            .join("");
    });
}

/* ---- Sensor Chart ---- */
function renderChart(history) {
    if (!history || history.length === 0) return;

    const labels = history.map((h) => h.timestamp);
    const doorDists = history.map((h) => h.door_dist || 0);
    const roomDists = history.map((h) => h.room_dist || 0);

    if (sensorChart) {
        sensorChart.data.labels = labels;
        sensorChart.data.datasets[0].data = doorDists;
        sensorChart.data.datasets[1].data = roomDists;
        sensorChart.update();
    } else {
        const ctx = document.getElementById("sensor-chart").getContext("2d");
        sensorChart = new Chart(ctx, {
            type: "line",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Door Distance (cm)",
                        data: doorDists,
                        borderColor: "#4da6ff",
                        backgroundColor: "rgba(77,166,255,0.1)",
                        fill: true,
                        tension: 0.3,
                        pointRadius: 0,
                    },
                    {
                        label: "Room Distance (cm)",
                        data: roomDists,
                        borderColor: "#4caf50",
                        backgroundColor: "rgba(76,175,80,0.1)",
                        fill: true,
                        tension: 0.3,
                        pointRadius: 0,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        labels: { color: "#e0e0e0" },
                    },
                },
                scales: {
                    x: {
                        ticks: { color: "#888" },
                        grid: { color: "#2a2d37" },
                    },
                    y: {
                        ticks: { color: "#888" },
                        grid: { color: "#2a2d37" },
                        title: {
                            display: true,
                            text: "Distance (cm)",
                            color: "#888",
                        },
                    },
                },
            },
        });
    }
}

/* ---- Init ---- */
checkFaceServer();
