
// The address of our FastAPI backend
const API_URL = "http://127.0.0.1:8000";

// This should match CURRENT_LIMIT in main.py
const CURRENT_LIMIT = 0.35;

// Dashboard elements
const voltageElement = document.getElementById("voltage");
const currentElement = document.getElementById("current");
const powerElement = document.getElementById("power");
const statusElement = document.getElementById("deviceStatus");
const connectionElement = document.getElementById("connectionStatus");
const lastUpdatedElement = document.getElementById("lastUpdated");
const readingsTable = document.getElementById("readingsTable");
const alertsList = document.getElementById("alertsList");

// Create the power graph
const chart = new Chart(
    document.getElementById("powerChart"),
    {
        type: "line",

        data: {
            labels: [],
            datasets: [{
                label: "Power (W)",
                data: [],
                borderColor: "#2563eb",
                backgroundColor: "rgba(37, 99, 235, 0.1)",
                tension: 0.3,
                fill: true
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true
                }
            }
        }
    }
);


// Convert a stored UTC timestamp into local time
function formatTime(timestamp) {
    if (!timestamp) return "--";

    const date = new Date(timestamp);

    if (isNaN(date.getTime())) {
        return timestamp;
    }

    return date.toLocaleString();
}


// Get readings from FastAPI
async function loadReadings() {
    const response = await fetch(`${API_URL}/readings`);

    if (!response.ok) {
        throw new Error("Could not retrieve readings");
    }

    const readings = await response.json();

    // Show the newest measurement
    if (readings.length > 0) {
        const latest = readings[0];

        voltageElement.textContent = latest.voltage.toFixed(2);
        currentElement.textContent = latest.current.toFixed(3);
        powerElement.textContent = latest.power.toFixed(2);

        lastUpdatedElement.textContent =
            "Last reading: " + formatTime(latest.timestamp);

        if (latest.current > CURRENT_LIMIT) {
            statusElement.textContent =
                "Warning: Overcurrent detected!";
            statusElement.className = "warning";
        } else {
            statusElement.textContent =
                "Current within configured limit";
            statusElement.className = "normal";
        }
    } else {
        statusElement.textContent = "Waiting for readings...";
        statusElement.className = "";
    }

    // Update the recent readings table
    readingsTable.innerHTML = "";

    if (readings.length === 0) {
        const row = readingsTable.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 4;
        cell.textContent = "No readings yet";
    }

    readings.slice(0, 10).forEach(reading => {
        const row = readingsTable.insertRow();

        row.insertCell().textContent =
            formatTime(reading.timestamp);

        row.insertCell().textContent =
            reading.voltage.toFixed(2) + " V";

        row.insertCell().textContent =
            reading.current.toFixed(3) + " A";

        row.insertCell().textContent =
            reading.power.toFixed(2) + " W";
    });

    // Update graph using the latest 20 readings
    const chartReadings = readings.slice(0, 20).reverse();

    chart.data.labels = chartReadings.map(
        reading => formatTime(reading.timestamp)
    );

    chart.data.datasets[0].data = chartReadings.map(
        reading => reading.power
    );

    chart.update();
}


// Get alerts from FastAPI
async function loadAlerts() {
    const response = await fetch(`${API_URL}/alerts`);

    if (!response.ok) {
        throw new Error("Could not retrieve alerts");
    }

    const alerts = await response.json();

    alertsList.innerHTML = "";

    if (alerts.length === 0) {
        alertsList.textContent = "No alerts recorded.";
        return;
    }

    alerts.slice(0, 10).forEach(alert => {
        const box = document.createElement("div");
        box.className = "alert";

        const message = document.createElement("p");
        message.textContent = alert.message;

        const time = document.createElement("small");
        time.textContent = formatTime(alert.timestamp);

        box.appendChild(message);
        box.appendChild(time);

        alertsList.appendChild(box);
    });
}


// Refresh the dashboard every two seconds
async function updateDashboard() {
    try {
        await Promise.all([
            loadReadings(),
            loadAlerts()
        ]);

        connectionElement.textContent = "API Connected";
        connectionElement.className = "status online";

    } catch (error) {
        connectionElement.textContent = "API Offline";
        connectionElement.className = "status offline";

        statusElement.textContent =
            "Cannot retrieve monitoring data";
        statusElement.className = "warning";

        console.error("Dashboard error:", error);
    }
}

// Load immediately and repeat every 2 seconds
updateDashboard();
setInterval(updateDashboard, 2000);
