
// SafeSocket - Dashboard
// Live system overview

const DASH_API_URL = window.SafeSocketAuth.apiBase;
const DASH_REFRESH_MS = 2000;

let dashboardChart = null;
let dashboardRefreshing = false;

const dashElement = id => document.getElementById(id);


function dashText(id, value) {
    dashElement(id).textContent = value;
}


function dashNumber(value, digits = 2) {
    if (value === null || value === undefined) {
        return "--";
    }

    const number = Number(value);

    return Number.isFinite(number)
        ? number.toFixed(digits)
        : "--";
}


function dashDate(value) {
    if (!value) return "Not available";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "Invalid timestamp"
        : date.toLocaleString("en-IE");
}


async function dashFetch(path) {
    const response = await fetch(
        `${DASH_API_URL}${path}`,
        {
            credentials: "include",
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            `${path}: HTTP ${response.status}`
        );
    }

    return response.json();
}


// Update the four measurement cards
function displayDashboardReading(reading) {
    if (!reading) {
        ["dashVoltage", "dashCurrent", "dashPower",
            "dashEnergy"].forEach(id => dashText(id, "--"));

        return;
    }

    dashText(
        "dashVoltage",
        dashNumber(reading.voltage)
    );

    dashText(
        "dashCurrent",
        dashNumber(reading.current, 3)
    );

    dashText(
        "dashPower",
        dashNumber(reading.power, 3)
    );

    dashText(
        "dashEnergy",
        dashNumber(reading.energy_wh, 4)
    );
}


// Display the authoritative device status
function displayDashboardStatus(status) {
    const state = status.state || "UNKNOWN";

    const stateElement = dashElement(
        "dashDeviceState"
    );

    stateElement.textContent =
        state.replaceAll("_", " ");

    stateElement.dataset.state = state;

    dashText(
        "dashCurrentLimit",
        `${dashNumber(status.current_limit)} A`
    );

    dashText(
        "dashLastReading",
        dashDate(status.last_reading)
    );

    dashText(
        "dashFaultStatus",
        status.fault_latched ? "LATCHED" : "CLEAR"
    );

    let description;

    switch (state) {
        case "NORMAL":
            description =
                "Fresh sensor readings are within " +
                "the configured current limit.";
            break;

        case "FAULT_LATCHED":
            description =
                "An overcurrent fault remains latched. " +
                "Open Safety to inspect and reset it.";
            break;

        case "OFFLINE":
            description =
                "Sensor readings are stale. " +
                (status.fault_latched
                    ? "A previous fault is still latched."
                    : "Check the data source.");
            break;

        case "NO_DATA":
            description =
                "Waiting for the first sensor reading.";
            break;

        default:
            description =
                "Device status is unavailable.";
    }

    dashText("dashDeviceDescription", description);
}


// Update the compact power graph
function displayDashboardChart(readings) {
    if (typeof Chart === "undefined") {
        console.warn("Chart.js is unavailable.");
        return;
    }

    const sorted = [...readings].sort(
        (a, b) => new Date(a.timestamp) -
            new Date(b.timestamp)
    );

    const lastThirty = sorted.slice(-30);

    const labels = lastThirty.map(
        reading => new Date(
            reading.timestamp
        ).toLocaleTimeString("en-IE")
    );

    const values = lastThirty.map(
        reading => Number(reading.power)
    );

    if (dashboardChart) {
        dashboardChart.data.labels = labels;
        dashboardChart.data.datasets[0].data = values;
        dashboardChart.update("none");
        return;
    }

    const canvas = dashElement(
        "dashboardPowerChart"
    );

    dashboardChart = new Chart(
        canvas.getContext("2d"),
        {
            type: "line",

            data: {
                labels,

                datasets: [{
                    label: "Power (W)",
                    data: values,
                    borderColor: "#2563eb",
                    backgroundColor:
                        "rgba(37, 99, 235, 0.10)",
                    fill: true,
                    tension: 0.25,
                    pointRadius: 2
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,

                scales: {
                    y: {
                        beginAtZero: true
                    },
                    x: {
                        ticks: {
                            maxTicksLimit: 6
                        }
                    }
                }
            }
        }
    );
}


// Display the latest three safety events
function displayDashboardEvents(alerts) {
    const container = dashElement(
        "dashboardEvents"
    );

    container.replaceChildren();

    const latest = [...alerts]
        .sort(
            (a, b) => new Date(b.timestamp) -
                new Date(a.timestamp)
        )
        .slice(0, 3);

    if (latest.length === 0) {
        const empty = document.createElement("p");

        empty.textContent =
            "No safety events recorded yet.";

        container.appendChild(empty);
        return;
    }

    latest.forEach(alert => {
        const message = String(alert.message || "");
        const recovery = /reset|recover/i.test(message);

        const card = document.createElement("article");
        card.className = recovery
            ? "dashboard-event dashboard-event-success"
            : "dashboard-event dashboard-event-warning";

        const heading = document.createElement("strong");
        heading.textContent = recovery
            ? "Recovery Event"
            : "Safety Warning";

        const detail = document.createElement("p");
        detail.textContent = message;

        const time = document.createElement("small");
        time.textContent = dashDate(alert.timestamp);

        card.append(heading, detail, time);
        container.appendChild(card);
    });
}


// Refresh dashboard information
async function refreshDashboard() {
    if (dashboardRefreshing) return;

    dashboardRefreshing = true;

    const refreshButton = dashElement(
        "dashboardRefresh"
    );

    refreshButton.disabled = true;

    try {
        const results = await Promise.allSettled([
            dashFetch("/device/status"),
            dashFetch("/readings?limit=30"),
            dashFetch("/alerts?limit=3")
        ]);

        const [statusResult, readingsResult, alertsResult] =
            results;

        const statusOK = statusResult.status === "fulfilled";
        const readingsOK =
            readingsResult.status === "fulfilled";
        const alertsOK = alertsResult.status === "fulfilled";

        if (statusOK) {
            displayDashboardStatus(statusResult.value);
        } else {
            const state = dashElement("dashDeviceState");

            state.textContent = "UNAVAILABLE";
            state.dataset.state = "UNKNOWN";

            dashText(
                "dashDeviceDescription",
                "Unable to retrieve device status."
            );

            dashText("dashCurrentLimit", "--");
            dashText("dashLastReading", "--");
            dashText("dashFaultStatus", "--");
        }

        if (readingsOK) {
            const response = readingsResult.value;

            const readings = Array.isArray(response)
                ? response
                : response.readings;

            if (!Array.isArray(readings)) {
                throw new Error(
                    "Unexpected readings response"
                );
            }

            // Select the most recent record by timestamp.
            const sorted = [...readings].sort(
                (a, b) => new Date(b.timestamp) -
                    new Date(a.timestamp)
            );

            displayDashboardReading(sorted[0] || null);
            displayDashboardChart(readings);

        } else {
            displayDashboardReading(null);
        }

        if (alertsOK) {
            const response = alertsResult.value;

            const alerts = Array.isArray(response)
                ? response
                : response.alerts;

            if (Array.isArray(alerts)) {
                displayDashboardEvents(alerts);
            }
        }

        const passed = [
            statusOK, readingsOK, alertsOK
        ].filter(Boolean).length;

        dashText(
            "dashboardApiStatus",
            passed === 3
                ? "Connected to SafeSocket API"
                : `${passed} of 3 dashboard API checks passed`
        );

    } catch (error) {
        console.error("Dashboard error:", error);

        dashText(
            "dashboardApiStatus",
            `Dashboard error: ${error.message}`
        );

    } finally {
        dashboardRefreshing = false;
        refreshButton.disabled = false;
    }
}


dashElement("dashboardRefresh")
    .addEventListener("click", refreshDashboard);

refreshDashboard();
setInterval(refreshDashboard, DASH_REFRESH_MS);

// SafeSocket page restore refresh
window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        refreshDashboard();
    }
});
