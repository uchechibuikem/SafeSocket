
import sqlite3
from pathlib import Path

# SQLite database location
DATABASE = Path(__file__).resolve().parent / "safesocket.db"


def get_connection():
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    # Electrical measurements
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voltage REAL NOT NULL,
            current REAL NOT NULL,
            power REAL NOT NULL,
            timestamp TEXT NOT NULL,
            energy_wh REAL NOT NULL DEFAULT 0
        )
    """)

    # Warning history
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)

    # Configurable settings
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            name TEXT PRIMARY KEY,
            value REAL NOT NULL
        )
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO settings (name, value)
        VALUES ('current_limit', 0.35)
    """)

    # Persistent software fault state
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS device_state (
            id INTEGER PRIMARY KEY,
            fault_latched INTEGER NOT NULL DEFAULT 0,
            last_fault_at TEXT,
            last_reset_at TEXT
        )
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO device_state
        (id, fault_latched)
        VALUES (1, 0)
    """)

    # Migration for older databases
    cursor.execute("PRAGMA table_info(readings)")

    columns = [
        row["name"] for row in cursor.fetchall()
    ]

    if "energy_wh" not in columns:
        cursor.execute("""
            ALTER TABLE readings
            ADD COLUMN energy_wh REAL NOT NULL DEFAULT 0
        """)

    connection.commit()
    connection.close()


def get_current_limit():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT value FROM settings
        WHERE name = 'current_limit'
    """)

    result = cursor.fetchone()
    connection.close()

    return float(result["value"]) if result else 0.35


def save_current_limit(limit):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO settings (name, value)
        VALUES ('current_limit', ?)
        ON CONFLICT(name)
        DO UPDATE SET value = excluded.value
    """, (limit,))

    connection.commit()
    connection.close()
