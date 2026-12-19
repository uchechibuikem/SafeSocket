
// SafeSocket - History Page

const HISTORY_API_URL = window.SafeSocketAuth.apiBase;

const historyStatus = document.getElementById("historyStatus");
const historyTableBody = document.getElementById("historyTableBody");
const historyLimit = document.getElementById("historyLimit");
const refreshHistoryButton = document.getElementById("refreshHistory");

let historyChart = null;


// Convert a timestamp into a readable format
function formatHistoryTime(timestamp) {
    if (!timestamp) return "Unknown";

    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) {
        return "Invalid date";
    }

    return date.toLocaleString("en-IE");
}


// Load readings from the FastAPI backend
async function loadHistory() {
    const limit = Number(historyLimit.value);

    historyStatus.textContent = "Loading readings...";
    refreshHistoryButton.disabled = true;

    try {
        const response = await fetch(
            `${HISTORY_API_URL}/readings?limit=${limit}`,
            {
                credentials: "include",
                cache: "no-store"
            }
        );
        if (!response.ok) {
            throw new Error(`API returned HTTP ${response.status}`);
        }

        const result = await response.json();

        // Support both an array response and
        // an object containing a readings array.
        const readings = Array.isArray(result)
            ? result
            : result.readings;

        if (!Array.isArray(readings)) {
            throw new Error("Unexpected readings response format");
        }

        // If a backend ignores the limit parameter,
        // retain only the requested number of records.
        const selectedReadings = readings.slice(0, limit);

        updateHistorySummary(selectedReadings);
        renderHistoryTable(selectedReadings);
        renderHistoryChart(selectedReadings);

        historyStatus.textContent =
            `${selectedReadings.length} readings loaded successfully.`;

    } catch (error) {
        console.error("History loading error:", error);

        historyStatus.textContent =
            `Unable to load history: ${error.message}`;

        historyTableBody.innerHTML = `
            <tr>
                <td colspan="5">
                    Unable to retrieve readings from the API.
                </td>
            </tr>
        `;

    } finally {
        refreshHistoryButton.disabled = false;
    }
}


// Update summary cards
function updateHistorySummary(readings) {
    const count = readings.length;

    document.getElementById("totalReadings")
        .textContent = count;

    if (count === 0) {
        document.getElementById("averagePower")
            .textContent = "--";

        document.getElementById("peakCurrent")
            .textContent = "--";

        document.getElementById("latestEnergy")
            .textContent = "--";

        return;
    }

    const totalPower = readings.reduce(
        (sum, reading) => sum + Number(reading.power),
        0
    );

    const averagePower = totalPower / count;

    const peakCurrent = Math.max(
        ...readings.map(reading => Number(reading.current))
    );

    // Use the most recently timestamped reading
    const latest = [...readings].sort(
        (a, b) => new Date(b.timestamp) - new Date(a.timestamp)
    )[0];

    document.getElementById("averagePower")
        .textContent = averagePower.toFixed(3);

    document.getElementById("peakCurrent")
        .textContent = peakCurrent.toFixed(3);

    document.getElementById("latestEnergy")
        .textContent = Number(latest.energy_wh ?? 0).toFixed(4);
}


// Display saved measurements in the table
function renderHistoryTable(readings) {
    historyTableBody.innerHTML = "";

    if (readings.length === 0) {
        historyTableBody.innerHTML = `
            <tr>
                <td colspan="5">No readings available yet.</td>
            </tr>
        `;

        return;
    }

    const sorted = [...readings].sort(
        (a, b) => new Date(b.timestamp) - new Date(a.timestamp)
    );

    sorted.forEach(reading => {
        const row = document.createElement("tr");

        const values = [
            formatHistoryTime(reading.timestamp),
            `${Number(reading.voltage).toFixed(2)} V`,
            `${Number(reading.current).toFixed(3)} A`,
            `${Number(reading.power).toFixed(3)} W`,
            `${Number(reading.energy_wh ?? 0).toFixed(4)} Wh`
        ];

        values.forEach(value => {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        });

        historyTableBody.appendChild(row);
    });
}


// Draw historical power chart
function renderHistoryChart(readings) {
    if (typeof Chart === "undefined") {
        historyStatus.textContent =
            "Readings loaded, but the chart library is unavailable.";
        return;
    }

    const sorted = [...readings].sort(
        (a, b) => new Date(a.timestamp) - new Date(b.timestamp)
    );

    const labels = sorted.map(
        reading => formatHistoryTime(reading.timestamp)
    );

    const powerValues = sorted.map(
        reading => Number(reading.power)
    );

    if (historyChart) {
        historyChart.destroy();
    }

    const context = document.getElementById(
        "historyPowerChart"
    ).getContext("2d");

    historyChart = new Chart(context, {
        type: "line",

        data: {
            labels,

            datasets: [{
                label: "Power (W)",
                data: powerValues,
                borderColor: "#2563eb",
                backgroundColor: "rgba(37, 99, 235, 0.10)",
                fill: true,
                tension: 0.25,
                pointRadius: 2
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            plugins: {
                legend: {
                    display: true
                }
            },

            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Power (W)"
                    }
                },

                x: {
                    ticks: {
                        maxTicksLimit: 10
                    }
                }
            }
        }
    });
}


// Event listeners
refreshHistoryButton.addEventListener(
    "click",
    loadHistory
);

historyLimit.addEventListener(
    "change",
    loadHistory
);


// Load readings when page opens
loadHistory();

window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
        loadHistory();
    }
});



