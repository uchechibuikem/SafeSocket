
// SafeSocket backend address
const API_URL = "http://127.0.0.1:8000";

// Refresh dashboard every 2 seconds
const REFRESH_INTERVAL = 2000;

// Mark sensor data stale after 10 seconds
const SENSOR_TIMEOUT = 10000;

// Current threshold comes from the backend
let currentLimit = null;

// HTML elements
const voltageElement = document.getElementById("voltage");
const currentElement = document.getElementById("current");
const powerElement = document.getElementById("power");
const energyElement = document.getElementById("energy");

const connectionElement = document.getElementById(
    "connectionStatus"
);

const sensorElement = document.getElementById(
    "sensorStatus"
);

const deviceStatus = document.getElementById(
    "deviceStatus"
);

const lastUpdated = document.getElementById(
    "lastUpdated"
);

const readingsTable = document.getElementById(
    "readingsTable"
);

const alertsList = document.getElementById(
    "alertsList"
);

const currentLimitDisplay = document.getElementById(
    "currentLimit"
);

const settingsForm = document.getElementById(
    "settingsForm"
);

const limitInput = document.getElementById(
    "limitInput"
);

const settingsMessage = document.getElementById(
    "settingsMessage"
);

const saveLimitButton = document.getElementById(
    "saveLimitButton"
);


// Format ISO timestamps
function formatTime(timestamp) {
    if (!timestamp) {
        return "--";
    }

    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) {
        return "--";
    }

    return date.toLocaleString();
}


// Format sensor measurements safely
function formatNumber(value, decimals = 2) {
    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "--";
    }

    return number.toFixed(decimals);
}


// Check how old a reading is
function isReadingStale(timestamp) {
    if (!timestamp) {
        return true;
    }

    const readingTime = new Date(timestamp).getTime();

    if (Number.isNaN(readingTime)) {
        return true;
    }

    const age = Date.now() - readingTime;

    return age > SENSOR_TIMEOUT || age < -SENSOR_TIMEOUT;
}


// Set a status badge
function setStatus(element, message, type) {
    element.textContent = message;
    element.className = `status status-${type}`;
}


// Create chart if Chart.js has loaded
let powerChart = null;

if (typeof Chart !== "undefined") {
    const canvas = document.getElementById("powerChart");

    powerChart = new Chart(canvas, {
        type: "line",

        data: {
            labels: [],
            datasets: [{
                label: "Power (W)",
                data: [],
                borderColor: "#2563eb",
                backgroundColor: "rgba(37, 99, 235, 0.10)",
                tension: 0.3,
                fill: true,
                pointRadius: 2
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Power (W)"
                    }
                }
            },

            plugins: {
                legend: {
                    display: true
                }
            }
        }
    });
}


// Get data from an API endpoint
async function getData(endpoint) {
    const controller = new AbortController();

    const timeout = setTimeout(() => {
        controller.abort();
    }, 5000);

    try {
        const response = await fetch(
            `${API_URL}${endpoint}`,
            { signal: controller.signal }
        );

        if (!response.ok) {
            throw new Error(
                `${endpoint} returned ${response.status}`
            );
        }

        return await response.json();

    } finally {
        clearTimeout(timeout);
    }
}


// Retrieve saved settings
async function loadSettings() {
    const settings = await getData("/settings");

    currentLimit = Number(settings.current_limit);

    currentLimitDisplay.textContent = formatNumber(
        currentLimit, 2
    );

    // Don't overwrite while the user is typing
    if (document.activeElement !== limitInput) {
        limitInput.value = currentLimit;
    }
}


// Display readings
function displayReadings(readings) {
    readingsTable.replaceChildren();

    if (!Array.isArray(readings) || readings.length === 0) {
        const row = readingsTable.insertRow();
        const cell = row.insertCell();

        cell.colSpan = 5;
        cell.textContent = "No readings available.";

        voltageElement.textContent = "--";
        currentElement.textContent = "--";
        powerElement.textContent = "--";
        energyElement.textContent = "--";

        setStatus(sensorElement, "Waiting", "neutral");

        deviceStatus.textContent =
            "Waiting for sensor readings...";

        deviceStatus.className = "text-muted";

        lastUpdated.textContent = "Last reading: --";

        if (powerChart) {
            powerChart.data.labels = [];
            powerChart.data.datasets[0].data = [];
            powerChart.update();
        }

        return;
    }

    const latest = readings[0];

    // Update measurement cards
    voltageElement.textContent = formatNumber(
        latest.voltage, 2
    );

    currentElement.textContent = formatNumber(
        latest.current, 3
    );

    powerElement.textContent = formatNumber(
        latest.power, 3
    );

    energyElement.textContent = formatNumber(
        latest.energy_wh, 4
    );

    lastUpdated.textContent =
        `Last reading: ${formatTime(latest.timestamp)}`;

    // Check reading freshness before current warnings
    if (isReadingStale(latest.timestamp)) {
        setStatus(sensorElement, "Data Stale", "warning");

        deviceStatus.textContent =
            "No recent sensor data. Check the simulator or ESP32.";

        deviceStatus.className = "text-warning";

    } else if (currentLimit === null) {
        setStatus(sensorElement, "Receiving Data", "online");

        deviceStatus.textContent =
            "Readings received. Waiting for current limit settings.";

        deviceStatus.className = "text-muted";

    } else if (Number(latest.current) > currentLimit) {
        setStatus(sensorElement, "Overcurrent", "warning");

        deviceStatus.textContent =
            `Warning: Current exceeds ${currentLimit.toFixed(2)} A.`;

        deviceStatus.className = "text-warning";

    } else {
        setStatus(sensorElement, "Receiving Data", "online");

        deviceStatus.textContent =
            "Current is within the configured limit.";

        deviceStatus.className = "text-normal";
    }

    // Display latest 10 readings
    readings.slice(0, 10).forEach(reading => {
        const row = readingsTable.insertRow();

        const values = [
            formatTime(reading.timestamp),
            `${formatNumber(reading.voltage, 2)} V`,
            `${formatNumber(reading.current, 3)} A`,
            `${formatNumber(reading.power, 3)} W`,
            `${formatNumber(reading.energy_wh, 4)} Wh`
        ];

        values.forEach(value => {
            row.insertCell().textContent = value;
        });
    });

    // Draw chart in chronological order
    if (powerChart) {
        const chartReadings = readings
            .slice(0, 20)
            .reverse();

        powerChart.data.labels = chartReadings.map(
            reading => formatTime(reading.timestamp)
        );

        powerChart.data.datasets[0].data =
            chartReadings.map(
                reading => Number(reading.power)
            );

        powerChart.update();
    }
}


// Display saved alert events
function displayAlerts(alerts) {
    alertsList.replaceChildren();

    if (!Array.isArray(alerts) || alerts.length === 0) {
        const message = document.createElement("p");

        message.className = "muted";
        message.textContent = "No alerts recorded.";

        alertsList.appendChild(message);
        return;
    }

    alerts.slice(0, 10).forEach(alert => {
        const alertBox = document.createElement("div");

        alertBox.className = "alert";

        const message = document.createElement("p");
        message.textContent = alert.message;

        const time = document.createElement("small");
        time.textContent = formatTime(alert.timestamp);

        alertBox.appendChild(message);
        alertBox.appendChild(time);

        alertsList.appendChild(alertBox);
    });
}


// Refresh settings, readings and alerts
let refreshing = false;

async function updateDashboard() {
    if (refreshing) {
        return;
    }

    refreshing = true;

    try {
        // Settings must load before warning comparisons
        await loadSettings();

        const [readings, alerts] = await Promise.all([
            getData("/readings?limit=100"),
            getData("/alerts?limit=30")
        ]);

        displayReadings(readings);
        displayAlerts(alerts);

        setStatus(
            connectionElement,
            "API Connected",
            "online"
        );

    } catch (error) {
        setStatus(
            connectionElement,
            "API Offline / Error",
            "offline"
        );

        setStatus(
            sensorElement,
            "Unknown",
            "offline"
        );

        deviceStatus.textContent =
            "Unable to retrieve monitoring information.";

        deviceStatus.className = "text-warning";

        console.error("Dashboard update failed:", error);

    } finally {
        refreshing = false;
    }
}


// Save new current threshold
settingsForm.addEventListener("submit", async event => {
    event.preventDefault();

    const newLimit = Number(limitInput.value);

    if (
        !limitInput.value.trim() ||
        !Number.isFinite(newLimit) ||
        newLimit < 0.05 ||
        newLimit > 3.2
    ) {
        settingsMessage.textContent =
            "Enter a limit between 0.05 and 3.2 A.";

        settingsMessage.className = "text-warning";
        return;
    }

    saveLimitButton.disabled = true;

    settingsMessage.textContent = "Saving...";
    settingsMessage.className = "text-muted";

    try {
        const response = await fetch(
            `${API_URL}/settings`,
            {
                method: "PUT",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    current_limit: newLimit
                })
            }
        );

        if (!response.ok) {
            throw new Error(
                `Settings update failed: ${response.status}`
            );
        }

        const result = await response.json();

        currentLimit = Number(result.current_limit);

        currentLimitDisplay.textContent =
            formatNumber(currentLimit, 2);

        settingsMessage.textContent =
            "Current limit saved successfully!";

        settingsMessage.className = "text-normal";

        await updateDashboard();

    } catch (error) {
        settingsMessage.textContent =
            "Could not save the current limit.";

        settingsMessage.className = "text-warning";

        console.error("Settings error:", error);

    } finally {
        saveLimitButton.disabled = false;
    }
});


// Start polling the backend
updateDashboard();

setInterval(updateDashboard, REFRESH_INTERVAL);


// Device fault monitoring and recovery

const faultStateElement = document.getElementById("faultState");
const faultDescriptionElement = document.getElementById("faultDescription");
const resetFaultButton = document.getElementById("resetFaultButton");
const resetMessageElement = document.getElementById("resetMessage");

let resettingFault = false;

async function refreshFaultState() {
    try {
        const response = await fetch(
            `${API_URL}/device/status`,
            { cache: "no-store" }
        );

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        faultStateElement.textContent = data.state;
        faultStateElement.dataset.state = data.state;

        if (data.state === "NORMAL") {
            faultDescriptionElement.textContent =
                "Device is receiving safe current readings.";

        } else if (data.state === "FAULT_LATCHED") {
            faultDescriptionElement.textContent =
                "An overcurrent fault occurred. " +
                "A safe, fresh reading is needed before reset.";

        } else if (data.state === "OFFLINE") {
            faultDescriptionElement.textContent =
                "Sensor readings are stale. " +
                (data.fault_latched
                    ? "A previous fault is still latched."
                    : "Waiting for new readings.");

        } else {
            faultDescriptionElement.textContent =
                "Waiting for the first sensor reading.";
        }

        // Reset is allowed only with a fresh, safe reading.
        const canReset =
            data.state === "FAULT_LATCHED" &&
            data.fault_latched === true &&
            data.current !== null &&
            Number(data.current) <= Number(data.current_limit);

        resetFaultButton.disabled =
            !canReset || resettingFault;

    } catch (error) {
        faultStateElement.textContent = "API UNAVAILABLE";
        faultStateElement.dataset.state = "OFFLINE";

        faultDescriptionElement.textContent =
            "Could not retrieve device status.";

        resetFaultButton.disabled = true;

        console.error("Fault status error:", error);
    }
}


// Handle manual fault reset
resetFaultButton.addEventListener("click", async () => {
    if (resettingFault) return;

    resettingFault = true;
    resetFaultButton.disabled = true;
    resetMessageElement.textContent = "Resetting fault...";

    try {
        const response = await fetch(
            `${API_URL}/device/reset`,
            { method: "POST" }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "Fault reset failed"
            );
        }

        resetMessageElement.textContent = result.message;

    } catch (error) {
        resetMessageElement.textContent =
            `Reset failed: ${error.message}`;

    } finally {
        resettingFault = false;
        await refreshFaultState();
    }
});


// Start device-state polling
refreshFaultState();
setInterval(refreshFaultState, 2000);
