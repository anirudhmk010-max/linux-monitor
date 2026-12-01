
import os
import sqlite3

# ==========================================
# PROJECT PATHS
# ==========================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

REPORT_DIR = os.path.join(PROJECT_ROOT, "reports")
DATABASE_PATH = os.path.join(REPORT_DIR, "alerts.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    os.makedirs(REPORT_DIR, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    return connection


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    with get_connection() as connection:

        # Alert history
        connection.execute("""
            CREATE TABLE IF NOT EXISTS alert_history (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                source TEXT NOT NULL,
                resource TEXT NOT NULL,
                severity TEXT NOT NULL,

                value REAL,
                threshold REAL,

                message TEXT NOT NULL,

                event_type TEXT DEFAULT 'ALERT',

                timestamp TEXT NOT NULL
            )
        """)

        # Alert history index
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_alert_timestamp
            ON alert_history(timestamp)
        """)

        # Persistent active alerts
        connection.execute("""
            CREATE TABLE IF NOT EXISTS active_alerts (

                source TEXT NOT NULL,
                resource TEXT NOT NULL,

                severity TEXT NOT NULL,

                value REAL,
                threshold REAL,

                message TEXT NOT NULL,

                timestamp TEXT NOT NULL,

                PRIMARY KEY (source, resource)
            )
        """)

    print("[DATABASE] Alert database initialized successfully.")


# ==========================================
# SAVE ALERT HISTORY
# ==========================================

def save_alert(alert, event_type="ALERT"):

    try:

        with get_connection() as connection:

            connection.execute("""
                INSERT INTO alert_history (
                    source,
                    resource,
                    severity,
                    value,
                    threshold,
                    message,
                    event_type,
                    timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                alert.get("source", "Unknown"),
                alert.get("resource", "Unknown"),
                alert.get("severity", "INFO"),
                alert.get("value"),
                alert.get("threshold"),
                alert.get("message", ""),
                event_type,
                alert.get("timestamp", "")
            ))

        return True

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return False


# ==========================================
# GET ALERT HISTORY
# ==========================================

def get_alert_history(limit=100):

    try:

        with get_connection() as connection:

            rows = connection.execute("""
                SELECT *
                FROM alert_history
                ORDER BY id DESC
                LIMIT ?
            """, (limit,)).fetchall()

            return [dict(row) for row in rows]

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return []


# ==========================================
# LOAD ACTIVE ALERTS
# ==========================================

def load_active_alerts():

    try:

        with get_connection() as connection:

            rows = connection.execute("""
                SELECT *
                FROM active_alerts
                ORDER BY source, resource
            """).fetchall()

            return [dict(row) for row in rows]

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return []


# ==========================================
# INSERT OR UPDATE ACTIVE ALERT
# ==========================================

def upsert_active_alert(alert):

    try:

        with get_connection() as connection:

            connection.execute("""
                INSERT INTO active_alerts (
                    source,
                    resource,
                    severity,
                    value,
                    threshold,
                    message,
                    timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(source, resource)
                DO UPDATE SET

                    severity = excluded.severity,
                    value = excluded.value,
                    threshold = excluded.threshold,
                    message = excluded.message

            """, (
                alert.get("source", "Unknown"),
                alert.get("resource", "Unknown"),
                alert.get("severity", "WARNING"),
                alert.get("value"),
                alert.get("threshold"),
                alert.get("message", ""),
                alert.get("timestamp", "")
            ))

        return True

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return False


# ==========================================
# DELETE RECOVERED ALERT
# ==========================================

def delete_active_alert(source, resource):

    try:

        with get_connection() as connection:

            connection.execute("""
                DELETE FROM active_alerts
                WHERE source = ? AND resource = ?
            """, (source, resource))

        return True

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return False


# ==========================================
# DELETE SERVER ACTIVE ALERTS
# ==========================================

def delete_source_active_alerts(source):

    try:

        with get_connection() as connection:

            connection.execute("""
                DELETE FROM active_alerts
                WHERE source = ?
            """, (source,))

        return True

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)
        return False


# ==========================================
# CLEAR ALERT HISTORY
# ==========================================

def clear_alert_history():

    with get_connection() as connection:

        connection.execute("DELETE FROM alert_history")

    print("[DATABASE] Alert history cleared.")


# ==========================================
# GET ALERT STATISTICS
# ==========================================

def get_alert_statistics():

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # Total alert events
        cursor.execute("""
            SELECT COUNT(*)
            FROM alert_history
            WHERE event_type = 'ALERT'
        """)

        total_alerts = cursor.fetchone()[0]

        # Total recovered events
        cursor.execute("""
            SELECT COUNT(*)
            FROM alert_history
            WHERE event_type = 'RECOVERY'
        """)

        recovered_alerts = cursor.fetchone()[0]

        # Total active alerts
        cursor.execute("""
            SELECT COUNT(*)
            FROM active_alerts
        """)

        active_alerts = cursor.fetchone()[0]

        # Active critical alerts
        cursor.execute("""
            SELECT COUNT(*)
            FROM active_alerts
            WHERE severity = 'CRITICAL'
        """)

        critical_alerts = cursor.fetchone()[0]

        # Active warning alerts
        cursor.execute("""
            SELECT COUNT(*)
            FROM active_alerts
            WHERE severity = 'WARNING'
        """)

        warning_alerts = cursor.fetchone()[0]

        return {
            "total_alerts": total_alerts,
            "active_alerts": active_alerts,
            "critical_alerts": critical_alerts,
            "warning_alerts": warning_alerts,
            "recovered_alerts": recovered_alerts
        }

    except sqlite3.Error as error:

        print("[DATABASE ERROR]", error)

        return {}

    finally:

        connection.close()

