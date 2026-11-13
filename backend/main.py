from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from database import get_current_limit, save_current_limit
from fastapi import FastAPI, HTTPException, Query
from fastapi import HTTPException

from database import create_tables, get_connection

app = FastAPI(title="SafeSocket API")

# Allow the frontend to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"]
)


# Example threshold 
CURRENT_LIMIT = 0.35

# Create database tables when the application starts
create_tables()


# Defines the information ESP32 sends
class SensorReading(BaseModel):
    voltage: float = Field(ge=0, le=26)
    current: float = Field(ge=0, le=3.2)


@app.get("/")
def home():
    return {"message": "SafeSocket API is running"}


# Receive a reading from the ESP32

@app.post("/readings")
def add_reading(reading: SensorReading):
    # Calculate power in watts
    power = round(reading.voltage * reading.current, 3)

    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    connection = get_connection()
    cursor = connection.cursor()

    # Get the previous reading
    cursor.execute("""
        SELECT power, energy_wh, timestamp
        FROM readings
        ORDER BY id DESC
        LIMIT 1
    """)

    previous = cursor.fetchone()

    energy_wh = 0.0

    if previous is not None:
        energy_wh = previous["energy_wh"]

        previous_time = datetime.fromisoformat(
            previous["timestamp"]
        )

        # Support timestamps from older versions
        if previous_time.tzinfo is None:
            previous_time = previous_time.replace(
                tzinfo=timezone.utc
            )

        seconds = (now - previous_time).total_seconds()

        # Only accumulate over short, continuous intervals
        if 0 < seconds <= 10:
            hours = seconds / 3600

            # Average power between two readings
            average_power = (
                previous["power"] + power
            ) / 2

            energy_wh += average_power * hours

    # Save the new reading and accumulated energy
    cursor.execute("""
        INSERT INTO readings
        (voltage, current, power, timestamp, energy_wh)
        VALUES (?, ?, ?, ?, ?)
    """, (
        reading.voltage,
        reading.current,
        power,
        timestamp,
        energy_wh
    ))

    warning = reading.current > CURRENT_LIMIT

    if warning:
        cursor.execute("""
            INSERT INTO alerts (message, timestamp)
            VALUES (?, ?)
        """, ("Overcurrent detected", timestamp))


    # Latch an overcurrent fault until manually reset
    if warning:
        connection.execute("""
                UPDATE device_state
                SET fault_latched = 1,
                    last_fault_at = CASE
                        WHEN fault_latched = 0 THEN ?
                        ELSE last_fault_at
                    END
                WHERE id = 1
            """, (timestamp,))


    connection.commit()
    connection.close()

    return {
        "voltage": reading.voltage,
        "current": reading.current,
        "power": power,
        "energy_wh": round(energy_wh, 6),
        "warning": warning,
        "message": "Reading saved successfully"
    }



# Get every reading, newest first
@app.get("/readings")
def get_readings():
    connection = get_connection()
    connection.row_factory = __import__("sqlite3").Row
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM readings ORDER BY id DESC")
    readings = [dict(row) for row in cursor.fetchall()]

    connection.close()
    return readings


# Get the latest measurement
@app.get("/readings/latest")
def get_latest_reading():
    connection = get_connection()
    connection.row_factory = __import__("sqlite3").Row
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM readings ORDER BY id DESC LIMIT 1"
    )
    reading = cursor.fetchone()
    connection.close()

    if reading is None:
        return {"message": "No readings available"}

    return dict(reading)


# Get warning events
@app.get("/alerts")
def get_alerts():
    connection = get_connection()
    connection.row_factory = __import__("sqlite3").Row
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM alerts ORDER BY id DESC")
    alerts = [dict(row) for row in cursor.fetchall()]

    connection.close()
    return alerts


# Data model for updating the current threshold
class CurrentLimitSetting(BaseModel):
    current_limit: float = Field(
        ge=0.05,
        le=3.2,
        allow_inf_nan=False
    )


# Retrieve the current threshold
@app.get("/settings")
def get_settings():
    return {
        "current_limit": get_current_limit()
    }


# Update the current threshold
@app.put("/settings")
def update_settings(setting: CurrentLimitSetting):
    save_current_limit(setting.current_limit)

    return {
        "message": "Current limit saved successfully",
        "current_limit": get_current_limit()
    }


# A reading is stale after 10 seconds
DEVICE_TIMEOUT_SECONDS = 10


def get_device_status_data():
    now = datetime.now(timezone.utc)

    with get_connection() as connection:
        latest = connection.execute("""
            SELECT current, timestamp
            FROM readings
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        saved_state = connection.execute("""
            SELECT fault_latched, last_fault_at, last_reset_at
            FROM device_state
            WHERE id = 1
        """).fetchone()

    fault_latched = bool(saved_state["fault_latched"])
    current_limit = get_current_limit()

    if latest is None:
        return {
            "state": "NO_DATA",
            "fault_latched": fault_latched,
            "current_limit": current_limit,
            "last_reading": None,
            "last_fault_at": saved_state["last_fault_at"],
            "last_reset_at": saved_state["last_reset_at"]
        }

    last_time = datetime.fromisoformat(
        latest["timestamp"]
    )

    if last_time.tzinfo is None:
        last_time = last_time.replace(
            tzinfo=timezone.utc
        )

    age_seconds = (
        now - last_time
    ).total_seconds()

    if age_seconds > DEVICE_TIMEOUT_SECONDS:
        state = "OFFLINE"

    elif fault_latched:
        state = "FAULT_LATCHED"

    elif float(latest["current"]) > current_limit:
        state = "FAULT_LATCHED"

    else:
        state = "NORMAL"

    return {
        "state": state,
        "fault_latched": fault_latched,
        "current_limit": current_limit,
        "current": float(latest["current"]),
        "age_seconds": round(age_seconds, 2),
        "last_reading": latest["timestamp"],
        "last_fault_at": saved_state["last_fault_at"],
        "last_reset_at": saved_state["last_reset_at"]
    }


@app.get("/device/status")
def get_device_status():
    return get_device_status_data()


@app.post("/device/reset")
def reset_device_fault():
    status = get_device_status_data()

    if status["state"] in ("OFFLINE", "NO_DATA"):
        raise HTTPException(
            status_code=409,
            detail="Cannot reset without fresh sensor data"
        )

    if status["current"] > status["current_limit"]:
        raise HTTPException(
            status_code=409,
            detail="Current is still above the configured limit"
        )

    timestamp = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        connection.execute("""
            UPDATE device_state
            SET fault_latched = 0,
                last_reset_at = ?
            WHERE id = 1
        """, (timestamp,))

        connection.execute("""
            INSERT INTO alerts (message, timestamp)
            VALUES (?, ?)
        """, (
            "Software fault latch manually reset",
            timestamp
        ))

    return {
        "message": "Software fault reset successfully",
        "state": "NORMAL"
    }
