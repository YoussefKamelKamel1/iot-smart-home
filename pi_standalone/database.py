"""
Smart Home Standalone - Database Module
-----------------------------------------
SQLite database for event logging, sensor data, and face recognition records.
Schema is identical to the original pi/database.py.
"""

import sqlite3
import datetime
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "events.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            type TEXT NOT NULL,
            description TEXT,
            snapshot_path TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS sensor_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            door_dist REAL,
            room_dist REAL,
            ir_motion INTEGER,
            door_locked INTEGER
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS face_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            person_name TEXT,
            confidence REAL,
            snapshot_path TEXT
        )
    """)

    conn.commit()
    conn.close()


def log_event(event_type, description="", snapshot_path=""):
    conn = get_connection()
    c = conn.cursor()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO events (timestamp, type, description, snapshot_path) VALUES (?, ?, ?, ?)",
        (now, event_type, description, snapshot_path),
    )
    conn.commit()
    conn.close()


def log_sensor_data(door_dist, room_dist, ir_motion, door_locked):
    conn = get_connection()
    c = conn.cursor()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO sensor_log (timestamp, door_dist, room_dist, ir_motion, door_locked) VALUES (?, ?, ?, ?, ?)",
        (now, door_dist, room_dist, ir_motion, int(door_locked)),
    )
    conn.commit()
    conn.close()


def log_face_detection(person_name, confidence, snapshot_path=""):
    conn = get_connection()
    c = conn.cursor()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(
        "INSERT INTO face_log (timestamp, person_name, confidence, snapshot_path) VALUES (?, ?, ?, ?)",
        (now, person_name, confidence, snapshot_path),
    )
    conn.commit()
    conn.close()


def get_recent_events(limit=50):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_sensor_history(minutes=60):
    conn = get_connection()
    c = conn.cursor()
    since = (datetime.datetime.now() - datetime.timedelta(minutes=minutes)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    c.execute(
        "SELECT * FROM sensor_log WHERE timestamp >= ? ORDER BY id ASC", (since,)
    )
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_face_log(limit=20):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM face_log ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows


def get_latest_sensor():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM sensor_log ORDER BY id DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None
