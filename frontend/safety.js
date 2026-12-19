
// SafeSocket - Safety Centre

const SAFETY_API_URL = window.SafeSocketAuth.apiBase;
const SAFETY_REFRESH_MS = 2000;
const SAFETY_STALE_SECONDS = 10;

const deviceStateElement =
    document.getElementById("safetyDeviceState");

const resetButton =
    document.getElementById("safetyResetButton");

const resetMessage =
    document.getElementById("safetyResetMessage");

const apiStatus =
    document.getElementById("safetyApiStatus");

let resetting = false;
let refreshing = false;


function setText(id, value) {
    document.getElementById(id).textContent = value;
}


function formatDate(timestamp) {
    if (!timestamp) return "Not recorded";

    const date = new Date(timestamp);

    return Number.isNaN(date.getTime())
        ? "Invalid timestamp"
        : date.toLocaleString("en-IE");
}


async function safetyGet(path) {
    const response = await fetch(
        `${SAFETY_API_URL}${path}`,
        {
            credentials: "include",
            cache: "no-store"
        }
    );

    if (!response.ok) {
        throw new Error(
            `${path} returned HTTP ${response.status}`
        );
    }

    return response.json();
}


// Render current device status
function displaySafetyStatus(data) {
    const state = data.state || "UNKNOWN";
    const current = data.current;
    const limit = Number(data.current_limit);
    const age = Number(data.age_seconds);

    deviceStateElement.textContent =
        state.replaceAll("_", " ");

    deviceStateElement.dataset.state = state;

    setText(
        "safetyCurrentLimit",
        Number.isFinite(limit)
            ? limit.toFixed(2)
            : "--"
    );

    setText(
        "safetyLatestCurrent",
        current !== null && current !== undefined
            ? Number(current).toFixed(3)
            : "--"
    );

    setText(
        "safetyReadingAge",
        data.age_seconds !== undefined &&
            data.age_seconds !== null
            ? Math.max(0, age).toFixed(1)
            : "--"
    );

    setText(
        "safetyFaultFlag",
        data.fault_latched
            ? "Software fault is latched"
            : "No latched software fault"
    );

    setText(
        "safetyLastFault",
        formatDate(data.last_fault_at)
    );

    setText(
        "safetyLastReset",
        formatDate(data.last_reset_at)
    );

    setText(
        "safetyLastReading",
        formatDate(data.last_reading)
    );

    let description = "";

    switch (state) {
        case "NORMAL":
            description =
                "Fresh sensor readings are within " +
                "the configured current limit.";
            break;

        case "FAULT_LATCHED":
            description =
                "An overcurrent fault was detected. " +
                "The stored fault requires manual reset.";
            break;

        case "OFFLINE":
            description =
                "Sensor readings are stale. " +
                "Wait for new readings before attempting recovery.";
            break;

        case "NO_DATA":
            description =
                "No sensor readings have been received yet.";
            break;

        default:
            description =
                "Device state could not be determined.";
    }

    setText("safetyDescription", description);

    const validCurrent =
        current !== null &&
        current !== undefined &&
        Number.isFinite(Number(current));

    const fresh =
        Number.isFinite(age) &&
        age >= -SAFETY_STALE_SECONDS &&
        age <= SAFETY_STALE_SECONDS;

    const safe =
        validCurrent &&
        Number.isFinite(limit) &&
        Number(current) <= limit;

    resetButton.disabled = !(
        data.fault_latched === true &&
        state === "FAULT_LATCHED" &&
        fresh &&
        safe &&
        !resetting
    );
}


// Render alerts without inserting untrusted HTML
function displaySafetyEvents(alerts) {
    const container =
        document.getElementById("safetyEvents");

    container.replaceChildren();

    setText(
        "safetyEventCount",
        `${alerts.length} events`
    );

    if (alerts.length === 0) {
        const empty = document.createElement("p");
        empty.textContent =
            "No safety events have been recorded.";
        container.appendChild(empty);
        return;
    }

    const sorted = [...alerts].sort(
        (a, b) =>
            new Date(b.timestamp) - new Date(a.timestamp)
    );

    sorted.forEach(alert => {
        const message = String(alert.message || "");

        const isRecovery =
            /reset|recover/i.test(message);

        const card = document.createElement("article");
        card.className = isRecovery
            ? "safety-event safety-event-success"
            : "safety-event safety-event-warning";

        const heading = document.createElement("strong");
        heading.textContent = isRecovery
            ? "Recovery Event"
            : "Safety Warning";

        const messageElement = document.createElement("p");
        messageElement.textContent = message;

        const time = document.createElement("small");
        time.textContent =
            formatDate(alert.timestamp);

        card.append(heading, messageElement, time);
        container.appendChild(card);
    });
}


// Update the Safety Centre
async function refreshSafety() {
    if (refreshing || resetting) return;

    refreshing = true;

    try {
        const [status, response] = await Promise.all([
            safetyGet("/device/status"),
            safetyGet("/alerts?limit=30")
        ]);

        const alerts = Array.isArray(response)
            ? response
            : response.alerts;

        if (!Array.isArray(alerts)) {
            throw new Error(
                "Unexpected alert response format"
            );
        }

        displaySafetyStatus(status);
        displaySafetyEvents(alerts);

        apiStatus.textContent =
            "Connected to SafeSocket API";

    } catch (error) {
        console.error("Safety page error:", error);

        apiStatus.textContent =
            `Unable to refresh safety data: ${error.message}`;

        deviceStateElement.textContent = "UNAVAILABLE";
        deviceStateElement.dataset.state = "UNKNOWN";
        resetButton.disabled = true;

    } finally {
        refreshing = false;
    }
}


// Manual fault reset
resetButton.addEventListener("click", async () => {
    if (resetting || resetButton.disabled) return;

    resetting = true;
    resetButton.disabled = true;
    resetMessage.textContent = "Resetting software fault...";

    try {
        const response = await fetch(
            `${SAFETY_API_URL}/device/reset`,
            { method: "POST" }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || `HTTP ${response.status}`
            );
        }

        resetMessage.textContent =
            result.message || "Fault reset successful";

    } catch (error) {
        resetMessage.textContent =
            `Reset failed: ${error.message}`;

    } finally {
        resetting = false;
        await refreshSafety();
    }
});


document.getElementById("refreshSafety")
    .addEventListener("click", refreshSafety);


refreshSafety();
setInterval(refreshSafety, SAFETY_REFRESH_MS);

// SafeSocket page restore refresh
window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        refreshSafety();
    }
});
