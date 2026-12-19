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

from fastapi import Request, Response
from itsdangerous import (
    URLSafeTimedSerializer,
    BadSignature,
    SignatureExpired,
)

from auth import verify_password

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
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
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

def require_admin(request: Request):
    """
    Require a valid administrator session
    before accessing dashboard endpoints.
    """
    return get_logged_in_user(request)

def require_trusted_origin(request: Request):
    """Reject state-changing requests from untrusted origins."""

    configured_origins = os.getenv(
        "TRUSTED_BROWSER_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500"
    )

    allowed_origins = {
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    }

    request_origin = request.headers.get("origin")

    if request_origin not in allowed_origins:
        raise HTTPException(
            status_code=403,
            detail="Untrusted or missing request origin"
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


@app.get("/readings", dependencies=[Depends(require_admin)])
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


@app.get("/readings/latest", dependencies=[Depends(require_admin)])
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

@app.get("/alerts", dependencies=[Depends(require_admin)])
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

@app.get("/settings", dependencies=[Depends(require_admin)])
def get_settings():
    return {
        "current_limit": get_current_limit()
    }


@app.put("/settings",dependencies=[Depends(require_admin), Depends(require_trusted_origin) ])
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


@app.get("/device/status", dependencies=[Depends(require_admin)])
def get_device_status():
    return get_device_status_data()


# -----------------------------------
# Manual software fault recovery
# -----------------------------------

@app.post( "/device/reset", dependencies=[  Depends(require_admin), Depends(require_trusted_origin)  ])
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

# ------------------------------------
# Administrator authentication
# ------------------------------------

SESSION_COOKIE = "safesocket_session"
SESSION_MAX_AGE = 3600


class LoginRequest(BaseModel):
    username: str
    password: str


def get_session_serializer():
    secret = os.getenv("SESSION_SECRET_KEY")

    if not secret or len(secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="Session authentication is not configured"
        )

    return URLSafeTimedSerializer(
        secret,
        salt="safesocket-admin-session"
    )


@app.post("/auth/login")
def login(credentials: LoginRequest, response: Response):
    username = os.getenv("ADMIN_USERNAME")
    password_hash = os.getenv("ADMIN_PASSWORD_HASH")

    if not username or not password_hash:
        raise HTTPException(
            status_code=503,
            detail="Administrator authentication is not configured"
        )

    valid_username = secrets.compare_digest(
        credentials.username.encode(),
        username.encode()
    )

    valid_password = verify_password(
        credentials.password,
        password_hash
    )

    if not (valid_username and valid_password):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    serializer = get_session_serializer()
    signed_session = serializer.dumps(
        {"user": username}
    )

    secure_cookie = (
        os.getenv("COOKIE_SECURE", "true").lower()
        == "true"
    )

    response.set_cookie(
        key=SESSION_COOKIE,
        value=signed_session,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=SESSION_MAX_AGE,
        path="/"
    )

    return {"message": "Login successful"}


@app.get("/auth/me")
def get_logged_in_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated"
        )

    try:
        session = get_session_serializer().loads(
            token,
            max_age=SESSION_MAX_AGE
        )
    except (BadSignature, SignatureExpired):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session"
        )

    username = os.getenv("ADMIN_USERNAME")

    if (
        not isinstance(session, dict)
        or not username
        or session.get("user") != username
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid session"
        )

    return {"username": username}

def require_admin(request: Request):
    """
    Require a valid administrator session
    before accessing protected endpoints.
    """
    return get_logged_in_user(request)

@app.post("/auth/logout")
def logout(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/"
    )

    return {"message": "Logged out"}
