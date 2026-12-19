
// SafeSocket - Diagnostics Page

const DIAG_API_URL = window.SafeSocketAuth.apiBase;
const DIAG_REFRESH_MS = 5000;
const DIAG_TIMEOUT_MS = 5000;

const refreshButton =
    document.getElementById("refreshDiagnostics");

let checking = false;

function diagText(id, value) {
    document.getElementById(id).textContent = value;
}

function diagStatus(id, value, status) {
    const element = document.getElementById(id);
    element.textContent = value;
    element.dataset.status = status;
}

function diagDate(timestamp) {
    if (!timestamp) return "Not available";

    const date = new Date(timestamp);

    return Number.isNaN(date.getTime())
        ? "Invalid timestamp"
        : date.toLocaleString("en-IE");
}

function diagNumber(value, digits = 2) {
    if (value === null || value === undefined) {
        return "--";
    }

    const number = Number(value);

    return Number.isFinite(number)
        ? number.toFixed(digits)
        : "--";
}


// Check an API endpoint with a timeout
async function checkEndpoint(path) {
    const controller = new AbortController();
    const timeout = setTimeout(
        () => controller.abort(),
        DIAG_TIMEOUT_MS
    );

    const start = performance.now();

    try {
        const response = await fetch(
            `${DIAG_API_URL}${path}`,
            {
                signal: controller.signal,
                credentials: "include",
                cache: "no-store"
            }
        );

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        return {
            ok: true,
            data,
            latency: performance.now() - start
        };

    } catch (error) {
        return {
            ok: false,
            data: null,
            latency: null,
            error: error.name === "AbortError"
                ? "Request timed out"
                : error.message
        };

    } finally {
        clearTimeout(timeout);
    }
}


// Display the result of an endpoint check
function displayCheck(elementId, result) {
    diagStatus(
        elementId,
        result.ok ? "PASS" : "FAIL",
        result.ok ? "online" : "offline"
    );

    document.getElementById(elementId).title =
        result.ok
            ? "Endpoint responded successfully"
            : result.error || "Endpoint failed";
}


// Run a full diagnostic check
async function runDiagnostics() {
    if (checking) return;

    checking = true;
    refreshButton.disabled = true;

    diagText(
        "diagnosticsMessage",
        "Running SafeSocket diagnostics..."
    );

    try {
        const [root, device, reading, settings] =
            await Promise.all([
                checkEndpoint("/"),
                checkEndpoint("/device/status"),
                checkEndpoint("/readings/latest"),
                checkEndpoint("/settings")
            ]);

        displayCheck("checkRoot", root);
        displayCheck("checkDevice", device);
        displayCheck("checkReading", reading);
        displayCheck("checkSettings", settings);

        // Root endpoint confirms backend availability
        diagStatus(
            "diagApi",
            root.ok ? "ONLINE" : "UNAVAILABLE",
            root.ok ? "online" : "offline"
        );

        // Response time for the root API request
        diagText(
            "diagLatency",
            root.ok
                ? `${Math.round(root.latency)} ms`
                : "--"
        );

        // Clear information before processing new results
        diagText("diagLastReading", "--");
        diagText("diagAge", "--");
        diagText("diagCurrent", "--");
        diagText("diagLimit", "--");

        if (device.ok) {
            const state = device.data;

            if (
                !state ||
                typeof state.state !== "string"
            ) {
                throw new Error(
                    "Invalid device status response"
                );
            }

            const sensorState =
                state.state === "OFFLINE"
                    ? "OFFLINE"
                    : state.state === "NO_DATA"
                        ? "NO DATA"
                        : "ACTIVE";

            diagStatus(
                "diagSensor",
                sensorState,
                sensorState === "ACTIVE"
                    ? "online"
                    : "offline"
            );

            diagStatus(
                "diagFault",
                state.fault_latched
                    ? "LATCHED"
                    : "CLEAR",
                state.fault_latched
                    ? "warning"
                    : "online"
            );

            diagText(
                "diagAge",
                state.age_seconds === null ||
                    state.age_seconds === undefined
                    ? "--"
                    : `${Math.max(0,
                        Number(state.age_seconds)
                    ).toFixed(1)} seconds`
            );

            diagText(
                "diagLastReading",
                diagDate(state.last_reading)
            );

            diagText(
                "diagCurrent",
                state.current === null ||
                    state.current === undefined
                    ? "--"
                    : `${diagNumber(state.current, 3)} A`
            );

            diagText(
                "diagLimit",
                `${diagNumber(state.current_limit)} A`
            );

            if (state.state === "OFFLINE") {
                diagText(
                    "diagRecommendation",
                    "Sensor data is stale. Start the " +
                    "simulator or check the ESP32 data " +
                    "source and backend connection."
                );

            } else if (state.state === "NO_DATA") {
                diagText(
                    "diagRecommendation",
                    "No readings have been received. " +
                    "Send measurements to the API."
                );

            } else if (state.fault_latched) {
                diagText(
                    "diagRecommendation",
                    "A software fault remains latched. " +
                    "Open Safety to inspect and reset " +
                    "it once conditions are safe."
                );

            } else {
                diagText(
                    "diagRecommendation",
                    "Device status is normal and " +
                    "sensor readings are fresh."
                );
            }

        } else {
            diagStatus(
                "diagSensor",
                "UNKNOWN",
                "offline"
            );

            diagStatus(
                "diagFault",
                "UNKNOWN",
                "offline"
            );

            diagText(
                "diagRecommendation",
                "Unable to retrieve device status. " +
                "Check the FastAPI server and " +
                "/device/status endpoint."
            );
        }

        // Settings can still be checked independently
        if (settings.ok && settings.data) {
            const limit = settings.data.current_limit;

            if (limit !== null && limit !== undefined) {
                diagText(
                    "diagLimit",
                    `${diagNumber(limit)} A`
                );
            }
        }

        if (!root.ok && !device.ok &&
            !reading.ok && !settings.ok) {
            diagText(
                "diagnosticsMessage",
                "Backend unavailable. Check that " +
                "FastAPI is running on port 8000."
            );

        } else {
            const passed = [
                root, device, reading, settings
            ].filter(result => result.ok).length;

            diagText(
                "diagnosticsMessage",
                `${passed} of 4 API checks passed. ` +
                `Last checked: ${new Date()
                    .toLocaleTimeString("en-IE")}`
            );
        }

    } catch (error) {
        console.error("Diagnostics error:", error);

        diagText(
            "diagnosticsMessage",
            `Diagnostics error: ${error.message}`
        );

        diagStatus("diagSensor", "UNKNOWN", "offline");
        diagStatus("diagFault", "UNKNOWN", "offline");

    } finally {
        checking = false;
        refreshButton.disabled = false;
    }
}


// Manual refresh
refreshButton.addEventListener(
    "click",
    runDiagnostics
);


// Initial check and periodic updates
runDiagnostics();
setInterval(runDiagnostics, DIAG_REFRESH_MS);

// SafeSocket page restore refresh
window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        runDiagnostics();
    }
});
