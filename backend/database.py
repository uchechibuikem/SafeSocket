
import sqlite3
from pathlib import Path

# Keep the database inside the backend folder
DATABASE = Path(__file__).resolve().parent / "safesocket.db"


def get_connection():
    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    # Table for electrical measurements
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

    # Table for warning events
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)

    # Table for configurable settings
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            name TEXT PRIMARY KEY,
            value REAL NOT NULL
        )
    """)

    # Insert default current limit if none exists
    cursor.execute("""
        INSERT OR IGNORE INTO settings (name, value)
        VALUES ('current_limit', 0.35)
    """)

    # Upgrade existing databases with energy tracking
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


# Get the saved current threshold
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


# Save a new current threshold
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
