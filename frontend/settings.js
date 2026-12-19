// SafeSocket - Settings Page
// Administrator-authenticated API requests

const SETTINGS_API_URL = window.SafeSocketAuth
    ? window.SafeSocketAuth.apiBase
    : "http://127.0.0.1:8000";

const DEFAULT_CURRENT_LIMIT = 0.35;
const MIN_CURRENT_LIMIT = 0.05;
const MAX_CURRENT_LIMIT = 3.2;

const settingsForm = document.getElementById("deviceSettingsForm");
const currentInput = document.getElementById("settingsCurrentInput");
const savedLimit = document.getElementById("savedCurrentLimit");
const settingsMessage = document.getElementById("settingsMessage");
const apiStatus = document.getElementById("settingsApiStatus");
const saveButton = document.getElementById("saveSettingsButton");
const defaultButton = document.getElementById("defaultSettingsButton");

let saving = false;

function showMessage(message, type = "info") {
    settingsMessage.textContent = message;
    settingsMessage.dataset.type = type;
}

async function loadDeviceSettings() {
    try {
        apiStatus.textContent = "Loading settings...";

        const response = await fetch(
            `${SETTINGS_API_URL}/settings`,
            {
                method: "GET",
                credentials: "include",
                cache: "no-store"
            }
        );

        if (!response.ok) {
            if (response.status === 401) {
                window.location.replace("login.html");
                return;
            }

            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();
        const limit = Number(data.current_limit);

        if (!Number.isFinite(limit)) {
            throw new Error("Invalid current limit returned by API");
        }

        savedLimit.textContent = `${limit.toFixed(2)} A`;
        currentInput.value = limit;

        apiStatus.textContent = "Connected to SafeSocket API";

    } catch (error) {
        apiStatus.textContent =
            `Unable to load settings: ${error.message}`;

        showMessage(
            "Unable to load settings. Check your connection and session.",
            "error"
        );

        console.error("Settings loading error:", error);
    }
}

async function saveDeviceSettings(limit) {
    if (
        !Number.isFinite(limit) ||
        limit < MIN_CURRENT_LIMIT ||
        limit > MAX_CURRENT_LIMIT
    ) {
        showMessage(
            "Enter a current limit between 0.05 A and 3.20 A.",
            "error"
        );
        return;
    }

    if (saving) return;

    saving = true;
    saveButton.disabled = true;
    defaultButton.disabled = true;

    showMessage("Saving settings...");

    try {
        const response = await fetch(
            `${SETTINGS_API_URL}/settings`,
            {
                method: "PUT",
                credentials: "include",
                cache: "no-store",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    current_limit: limit
                })
            }
        );

        if (!response.ok) {
            if (response.status === 401) {
                window.location.replace("login.html");
                return;
            }

            let errorMessage = `HTTP ${response.status}`;

            try {
                const result = await response.json();

                if (typeof result.detail === "string") {
                    errorMessage = result.detail;
                }
            } catch (_) {
                // Keep HTTP error message
            }

            throw new Error(errorMessage);
        }

        // Verify that the database persisted the updated limit
        const check = await fetch(
            `${SETTINGS_API_URL}/settings`,
            {
                method: "GET",
                credentials: "include",
                cache: "no-store"
            }
        );

        if (!check.ok) {
            throw new Error(
                "Setting saved, but verification failed"
            );
        }

        const verified = await check.json();
        const actualLimit = Number(verified.current_limit);

        if (
            !Number.isFinite(actualLimit) ||
            Math.abs(actualLimit - limit) > 0.000001
        ) {
            throw new Error(
                "Saved value does not match the request"
            );
        }

        savedLimit.textContent =
            `${actualLimit.toFixed(2)} A`;

        currentInput.value = actualLimit;

        showMessage(
            "Current limit saved successfully.",
            "success"
        );

        apiStatus.textContent =
            "Connected to SafeSocket API";

    } catch (error) {
        showMessage(
            `Unable to save settings: ${error.message}`,
            "error"
        );

        console.error("Settings save error:", error);

    } finally {
        saving = false;
        saveButton.disabled = false;
        defaultButton.disabled = false;
    }
}

settingsForm.addEventListener("submit", event => {
    event.preventDefault();

    if (!currentInput.checkValidity()) {
        currentInput.reportValidity();
        return;
    }

    saveDeviceSettings(Number(currentInput.value));
});

defaultButton.addEventListener("click", () => {
    currentInput.value = DEFAULT_CURRENT_LIMIT;

    showMessage(
        "Default selected. Click Save Settings to apply 0.35 A."
    );
});

loadDeviceSettings();
// SafeSocket page restore refresh
window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        loadDeviceSettings();
    }
});
