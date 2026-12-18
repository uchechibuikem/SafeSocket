import os
import secrets

from fastapi import Depends, Header

from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import (
    create_tables,
    get_connection,
    get_current_limit,
    save_current_limit,
)


# -----------------------------------
# Application configuration
# -----------------------------------

app = FastAPI(
    title="SafeSocket API",
    version="0.3.0",
    description="IoT electrical monitoring and software fault detection",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)

DEVICE_TIMEOUT_SECONDS = 10
MAX_ENERGY_INTERVAL_SECONDS = 10

# Create and migrate database tables

create_tables()
def verify_device_key(
    x_device_key: str | None = Header(default=None)
):
    expected_key = os.getenv("DEVICE_API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Device authentication is not configured"
        )

    if (
        x_device_key is None
        or not secrets.compare_digest(
            x_device_key,
            expected_key
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid device credentials"
        )

    return True

# -----------------------------------
# Data models
# -----------------------------------

class SensorReading(BaseModel):
    voltage: float = Field(
        ge=0,
        le=26,
        allow_inf_nan=False,
    )

    current: float = Field(
        ge=0,
        le=3.2,
        allow_inf_nan=False,
    )


class CurrentLimitSetting(BaseModel):
    current_limit: float = Field(
        ge=0.05,
        le=3.2,
        allow_inf_nan=False,
    )


# -----------------------------------
# Utility functions
# -----------------------------------

def parse_timestamp(value):
    parsed = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if parsed.tzinfo is None:
        parsed = parsed.replace(
            tzinfo=timezone.utc
        )

    return parsed.astimezone(timezone.utc)


def calculate_energy(
    previous,
    current_power,
    current_time,
):
    if previous is None:
        return 0.0

    energy_wh = float(previous["energy_wh"])

    previous_time = parse_timestamp(
        previous["timestamp"]
    )

    seconds = (
        current_time - previous_time
    ).total_seconds()

    if 0 < seconds <= MAX_ENERGY_INTERVAL_SECONDS:
        average_power = (
            float(previous["power"]) + current_power
        ) / 2

        energy_wh += (
            average_power * seconds / 3600
        )

    return energy_wh


# -----------------------------------
# Root endpoint
# -----------------------------------

@app.get("/")
def home():
    return {
        "message": "SafeSocket API is running"
    }


# -----------------------------------
# Sensor readings
# -----------------------------------
@app.post("/readings")
def add_reading(
    reading: SensorReading,
    authenticated: bool = Depends(verify_device_key)
):
    power = round(
        reading.voltage * reading.current,
        3
    )

    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()

    current_limit = get_current_limit()
    warning = reading.current > current_limit

    connection = get_connection()

    try:
        # Serialize reading updates and fault resets
        connection.execute("BEGIN IMMEDIATE")

        previous = connection.execute("""
            SELECT power, energy_wh, timestamp
            FROM readings
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        energy_wh = calculate_energy(
            previous,
            power,
            now,
        )

        connection.execute("""
            INSERT INTO readings (
                voltage,
                current,
                power,
                timestamp,
                energy_wh
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            reading.voltage,
            reading.current,
            power,
            timestamp,
            energy_wh,
        ))

        if warning:
            state = connection.execute("""
                SELECT fault_latched
                FROM device_state
                WHERE id = 1
            """).fetchone()

            if state is None:
                raise RuntimeError(
                    "Device state is not initialized"
                )

            already_latched = bool(
                state["fault_latched"]
            )

            if not already_latched:
                connection.execute("""
                    UPDATE device_state
                    SET fault_latched = 1,
                        last_fault_at = ?
                    WHERE id = 1
                """, (timestamp,))

                connection.execute("""
                    INSERT INTO alerts (
                        message,
                        timestamp
                    )
                    VALUES (?, ?)
                """, (
                    "Overcurrent detected",
                    timestamp,
                ))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return {
        "voltage": reading.voltage,
        "current": reading.current,
        "power": power,
        "energy_wh": round(energy_wh, 6),
        "warning": warning,
        "message": "Reading saved successfully",
    }


@app.get("/readings")
def get_readings(
    limit: int = Query(
        default=100,
        ge=1,
        le=1000,
    )
):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM readings
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


@app.get("/readings/latest")
def get_latest_reading():
    with get_connection() as connection:
        reading = connection.execute("""
            SELECT *
            FROM readings
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

    if reading is None:
        return {
            "message": "No readings available"
        }

    return dict(reading)


# -----------------------------------
# Alert history
# -----------------------------------

@app.get("/alerts")
def get_alerts(
    limit: int = Query(
        default=30,
        ge=1,
        le=1000,
    )
):
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM alerts
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


# -----------------------------------
# Current limit settings
# -----------------------------------

@app.get("/settings")
def get_settings():
    return {
        "current_limit": get_current_limit()
    }


@app.put("/settings")
def update_settings(setting: CurrentLimitSetting):
    save_current_limit(setting.current_limit)

    return {
        "message": "Current limit saved successfully",
        "current_limit": get_current_limit(),
    }


# -----------------------------------
# Device monitoring
# -----------------------------------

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
            SELECT
                fault_latched,
                last_fault_at,
                last_reset_at
            FROM device_state
            WHERE id = 1
        """).fetchone()

    if saved_state is None:
        raise HTTPException(
            status_code=500,
            detail="Device state not initialized"
        )

    fault_latched = bool(
        saved_state["fault_latched"]
    )

    current_limit = get_current_limit()

    if latest is None:
        return {
            "state": "NO_DATA",
            "fault_latched": fault_latched,
            "current_limit": current_limit,
            "current": None,
            "age_seconds": None,
            "last_reading": None,
            "last_fault_at": saved_state["last_fault_at"],
            "last_reset_at": saved_state["last_reset_at"],
        }

    last_time = parse_timestamp(
        latest["timestamp"]
    )

    age_seconds = (
        now - last_time
    ).total_seconds()

    current = float(latest["current"])

    if (
        age_seconds > DEVICE_TIMEOUT_SECONDS
        or age_seconds < 0
    ):
        state = "OFFLINE"

    elif fault_latched:
        state = "FAULT_LATCHED"

    elif current > current_limit:
        state = "OVERCURRENT"

    else:
        state = "NORMAL"

    return {
        "state": state,
        "fault_latched": fault_latched,
        "current_limit": current_limit,
        "current": current,
        "age_seconds": round(age_seconds, 2),
        "last_reading": latest["timestamp"],
        "last_fault_at": saved_state["last_fault_at"],
        "last_reset_at": saved_state["last_reset_at"],
    }


@app.get("/device/status")
def get_device_status():
    return get_device_status_data()


# -----------------------------------
# Manual software fault recovery
# -----------------------------------

@app.post("/device/reset")
def reset_device_fault():
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        state = connection.execute("""
            SELECT fault_latched
            FROM device_state
            WHERE id = 1
        """).fetchone()

        if state is None:
            raise HTTPException(
                status_code=500,
                detail="Device state not initialized"
            )

        if not bool(state["fault_latched"]):
            raise HTTPException(
                status_code=409,
                detail="No latched fault to reset"
            )

        latest = connection.execute("""
            SELECT current, timestamp
            FROM readings
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

        if latest is None:
            raise HTTPException(
                status_code=409,
                detail="Cannot reset without sensor data"
            )

        now = datetime.now(timezone.utc)
        reading_time = parse_timestamp(
            latest["timestamp"]
        )

        age_seconds = (
            now - reading_time
        ).total_seconds()

        if (
            age_seconds < 0
            or age_seconds > DEVICE_TIMEOUT_SECONDS
        ):
            raise HTTPException(
                status_code=409,
                detail="Cannot reset without fresh sensor data"
            )

        current_limit = get_current_limit()

        if float(latest["current"]) > current_limit:
            raise HTTPException(
                status_code=409,
                detail="Current is still above the configured limit"
            )

        timestamp = now.isoformat()

        connection.execute("""
            UPDATE device_state
            SET fault_latched = 0,
                last_reset_at = ?
            WHERE id = 1
        """, (timestamp,))

        connection.execute("""
            INSERT INTO alerts (
                message,
                timestamp
            )
            VALUES (?, ?)
        """, (
            "Software fault latch manually reset",
            timestamp,
        ))

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

    return {
        "message": "Software fault reset successfully",
        "state": "NORMAL",
    }
