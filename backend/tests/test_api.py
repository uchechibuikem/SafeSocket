import os
import importlib
from datetime import datetime, timedelta, timezone

from auth import hash_password
import pytest
from fastapi.testclient import TestClient

import database


# ------------------------------------
# Test setup
# ------------------------------------


@pytest.fixture
def setup_api(tmp_path, monkeypatch):
    """Use isolated SQLite data and test-only administrator credentials."""
    test_db = tmp_path / "test_safesocket.db"
    monkeypatch.setattr(database, "DATABASE", test_db)

    monkeypatch.setenv("DEVICE_API_KEY", "safesocket-local-test-key")
    monkeypatch.setenv("ADMIN_USERNAME", "admin")
    monkeypatch.setenv(
        "ADMIN_PASSWORD_HASH",
        hash_password("test-admin-password-123"),
    )
    monkeypatch.setenv(
        "SESSION_SECRET_KEY",
        "test-only-session-secret-key-123456789012345",
    )
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv(
        "TRUSTED_BROWSER_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500",
    )

    database.create_tables()
    main = importlib.import_module("main")

    with TestClient(main.app) as client:
        # Every request made by this client now carries a trusted Origin.
        client.headers.update({"Origin": "http://127.0.0.1:5500"})

        response = client.post(
            "/auth/login",
            json={
                "username": "admin",
                "password": "test-admin-password-123",
            },
        )
        assert response.status_code == 200, response.text
        yield client, main


def send_reading(client, current, voltage=5.0):
    return client.post(
        "/readings",
        json={
            "voltage": voltage,
            "current": current
        },
        headers={
            "X-Device-Key": os.environ["DEVICE_API_KEY"]
        }
    )



# ------------------------------------
# TEST 1 - API health
# ------------------------------------

def test_api_health(setup_api):
    client, _ = setup_api

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == (
        "SafeSocket API is running"
    )


# ------------------------------------
# TEST 2 - Sensor readings and power
# ------------------------------------

def test_sensor_reading(setup_api):
    client, _ = setup_api

    response = send_reading(
        client,
        current=0.20
    )

    assert response.status_code == 200

    result = response.json()

    assert result["voltage"] == 5.0
    assert result["current"] == 0.20
    assert result["power"] == 1.0
    assert result["warning"] is False

    latest = client.get("/readings/latest")

    assert latest.status_code == 200
    assert latest.json()["power"] == 1.0


# ------------------------------------
# TEST 3 - Energy calculation
# ------------------------------------

def test_energy_calculation(setup_api):
    _, main = setup_api

    previous_time = datetime(
        2026, 1, 1,
        tzinfo=timezone.utc
    )

    previous = {
        "power": 2.0,
        "energy_wh": 0.0,
        "timestamp": previous_time.isoformat()
    }

    current_time = previous_time + timedelta(
        seconds=2
    )

    energy = main.calculate_energy(
        previous,
        current_power=2.0,
        current_time=current_time
    )

    expected = 2.0 * 2.0 / 3600

    assert energy == pytest.approx(
        expected,
        abs=1e-9
    )


# ------------------------------------
# TEST 4 - Configurable current limit
# ------------------------------------

def test_current_limit_setting(setup_api):
    client, _ = setup_api

    update = client.put(
        "/settings",
        json={"current_limit": 0.25}
    )

    assert update.status_code == 200

    settings = client.get("/settings")

    assert settings.status_code == 200
    assert settings.json()["current_limit"] == 0.25

    response = send_reading(
        client,
        current=0.30
    )

    assert response.status_code == 200
    assert response.json()["warning"] is True


# ------------------------------------
# TEST 5 - Duplicate fault suppression
# ------------------------------------

def test_no_duplicate_fault_alerts(setup_api):
    client, _ = setup_api

    for current in [0.42, 0.43, 0.44]:
        response = send_reading(client, current)

        assert response.status_code == 200
        assert response.json()["warning"] is True

    alerts = client.get("/alerts").json()

    faults = [
        alert for alert in alerts
        if alert["message"] == "Overcurrent detected"
    ]

    assert len(faults) == 1

    status = client.get("/device/status").json()

    assert status["fault_latched"] is True


# ------------------------------------
# TEST 6 - Safe manual fault recovery
# ------------------------------------

def test_manual_fault_recovery(setup_api):
    client, _ = setup_api

    send_reading(client, 0.42)
    send_reading(client, 0.20)

    before = client.get("/device/status").json()

    assert before["fault_latched"] is True
    assert before["state"] == "FAULT_LATCHED"

    reset = client.post("/device/reset")

    assert reset.status_code == 200

    after = client.get("/device/status").json()

    assert after["fault_latched"] is False
    assert after["state"] == "NORMAL"

    # A second reset should be rejected
    second_reset = client.post("/device/reset")

    assert second_reset.status_code == 409


# ------------------------------------
# TEST 7 - Unsafe reset is rejected
# ------------------------------------

def test_unsafe_reset_rejected(setup_api):
    client, _ = setup_api

    send_reading(client, 0.42)

    reset = client.post("/device/reset")

    assert reset.status_code == 409

    status = client.get("/device/status").json()

    assert status["fault_latched"] is True


# ------------------------------------
# TEST 8 - Offline sensor detection
# ------------------------------------

def test_offline_detection(setup_api):
    client, _ = setup_api

    send_reading(client, 0.42)

    old_timestamp = (
        datetime.now(timezone.utc)
        - timedelta(seconds=30)
    ).isoformat()

    with database.get_connection() as connection:
        connection.execute("""
            UPDATE readings
            SET timestamp = ?
            WHERE id = (
                SELECT MAX(id)
                FROM readings
            )
        """, (old_timestamp,))

    response = client.get("/device/status")

    assert response.status_code == 200

    status = response.json()

    assert status["state"] == "OFFLINE"
    assert status["fault_latched"] is True

    reset = client.post("/device/reset")

    assert reset.status_code == 409


# ------------------------------------
# TEST 9 - API reading limits
# ------------------------------------

def test_reading_limit(setup_api):
    client, _ = setup_api

    for _ in range(5):
        response = send_reading(
            client,
            current=0.20
        )

        assert response.status_code == 200

    response = client.get("/readings?limit=3")

    assert response.status_code == 200
    assert len(response.json()) == 3


# ------------------------------------
# TEST 10 - Invalid sensor readings
# ------------------------------------

@pytest.mark.parametrize(
    "voltage,current",
    [
        (-1, 0.20),
        (30, 0.20),
        (5.0, -0.10),
        (5.0, 4.0),
    ]
)
def test_invalid_sensor_readings(
    setup_api,
    voltage,
    current
):
    client, _ = setup_api

    response = send_reading(
        client,
        current=current,
        voltage=voltage
    )

    assert response.status_code == 422


# ------------------------------------
# TEST 11 - Invalid current limit
# ------------------------------------

@pytest.mark.parametrize(
    "limit",
    [0.01, 4.0]
)
def test_invalid_current_limit(setup_api, limit):
    client, _ = setup_api

    response = client.put(
        "/settings",
        json={"current_limit": limit}
    )

    assert response.status_code == 422


# ------------------------------------
# TEST 12 - Missing device API key
# ------------------------------------

def test_missing_device_key(setup_api):
    client, _ = setup_api

    response = client.post(
        "/readings",
        json={"voltage": 5.0, "current": 0.2}
    )

    assert response.status_code == 401


# ------------------------------------
# TEST 13 - Incorrect device API key
# ------------------------------------

def test_invalid_device_key(setup_api):
    client, _ = setup_api

    response = client.post(
        "/readings",
        json={"voltage": 5.0, "current": 0.2},
        headers={"X-Device-Key": "incorrect-key"}
    )

    assert response.status_code == 401


# ------------------------------------
# TEST 14 - Valid device API key
# ------------------------------------

def test_valid_device_key(setup_api):
    client, _ = setup_api

    response = send_reading(
        client,
        current=0.20
    )

    assert response.status_code == 200

@pytest.mark.parametrize(
    "method, path, payload",
    [
        ("GET", "/readings", None),
        ("GET", "/readings/latest", None),
        ("GET", "/alerts", None),
        ("GET", "/settings", None),
        ("GET", "/device/status", None),
        ("PUT", "/settings", {"current_limit": 1.5}),
        ("POST", "/device/reset", None),
    ],
)
def test_dashboard_requires_login(
    setup_api, method, path, payload
):
    _, main = setup_api

    with TestClient(main.app) as anonymous_client:
        response = anonymous_client.request(
            method,
            path,
            json=payload
        )

    assert response.status_code == 401

@pytest.mark.parametrize(
    "method, path, payload",
    [
        ("PUT", "/settings", {"current_limit": 1.5}),
        ("POST", "/device/reset", None),
    ],
)
def test_untrusted_origin_rejected(setup_api, method, path, payload):
    """A signed-in administrator cannot submit an untrusted-origin request."""
    client, _ = setup_api
    response = client.request(
        method,
        path,
        headers={"Origin": "https://untrusted.example"},
        json=payload,
    )
    assert response.status_code == 403
