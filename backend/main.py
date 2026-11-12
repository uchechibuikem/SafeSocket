from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from datetime import datetime, timezone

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
    allow_methods=["GET", "POST"],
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
    power = round(reading.voltage * reading.current, 3)
    timestamp = datetime.now(timezone.utc).isoformat()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO readings
        (voltage, current, power, timestamp)
        VALUES (?, ?, ?, ?)
    """, (
        reading.voltage,
        reading.current,
        power,
        timestamp
    ))

    # Check whether the current is too high
    warning = reading.current > CURRENT_LIMIT

    if warning:
        cursor.execute("""
            INSERT INTO alerts (message, timestamp)
            VALUES (?, ?)
        """, ("Overcurrent detected", timestamp))

    connection.commit()
    connection.close()

    return {
        "power": power,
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
