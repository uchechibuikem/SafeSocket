
import sqlite3
from pathlib import Path

# Keep the database inside the backend folder
DATABASE = Path(__file__).resolve().parent / "safesocket.db"


def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)

    # Add the new column to an existing database
    cursor.execute("PRAGMA table_info(readings)")
    columns = [row["name"] for row in cursor.fetchall()]

    if "energy_wh" not in columns:
        cursor.execute("""
            ALTER TABLE readings
            ADD COLUMN energy_wh REAL NOT NULL DEFAULT 0
        """)

    # Check which columns already exist
    cursor.execute("PRAGMA table_info(readings)")

    columns = [
        row[1] for row in cursor.fetchall()
    ]

    # Add energy tracking to an existing database
    if "energy_wh" not in columns:
        cursor.execute("""
            ALTER TABLE readings
            ADD COLUMN energy_wh REAL NOT NULL DEFAULT 0
        """)
        
    connection.commit()
    connection.close()
