import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

sys.path.insert(0, PROJECT_ROOT)

from backend.config_manager import load_config
from backend.logger_config import logger


# ==========================================
# ALERT GENERATOR
# ==========================================

def generate_alert(source, resource, value, threshold):

    if value < threshold:
        return None

    severity = "WARNING"

    # Critical when usage exceeds warning threshold by 10%.
    if value >= min(threshold + 10, 100):
        severity = "CRITICAL"

    message = (
        f"{source}: {resource} usage is high: "
        f"{value}% (Threshold: {threshold}%)"
    )

    return {
        "source": source,
        "resource": resource,
        "value": value,
        "threshold": threshold,
        "severity": severity,
        "message": message,
        "timestamp": datetime.now().astimezone().isoformat()
    }


# ==========================================
# RESOURCE ALERT CHECKER
# ==========================================

def check_alerts(cpu, ram, disk, source="Local Server"):

    settings = load_config()

    cpu_limit = settings.getint(
        "THRESHOLDS", "cpu_warning"
    )

    ram_limit = settings.getint(
        "THRESHOLDS", "ram_warning"
    )

    disk_limit = settings.getint(
        "THRESHOLDS", "disk_warning"
    )

    thresholds = {
        "CPU": (cpu, cpu_limit),
        "RAM": (ram, ram_limit),
        "Disk": (disk, disk_limit)
    }

    alerts = []

    print("\n========== RESOURCE ALERTS ==========")

    for resource, (value, threshold) in thresholds.items():

        alert = generate_alert(
            source,
            resource,
            value,
            threshold
        )

        if alert:

            alerts.append(alert)

            print(
                f"[{alert['severity']}] "
                f"{alert['message']}"
            )

            if alert["severity"] == "CRITICAL":
                logger.error(alert["message"])
            else:
                logger.warning(alert["message"])

    if not alerts:

        print(
            f"{source}: All resources are within safe limits."
        )

    print("=====================================")

    return alerts


# ==========================================
# SERVER STATUS ALERT
# ==========================================

def check_server_status(source, status):

    if status == "Online":
        return None

    alert = {
        "source": source,
        "resource": "Server Status",
        "value": status,
        "threshold": "Online",
        "severity": "CRITICAL",
        "message": f"{source} is unavailable!",
        "timestamp": datetime.now().astimezone().isoformat()
    }

    logger.error(alert["message"])

    print("[CRITICAL]", alert["message"])

    return alert


# ==========================================
# TESTING
# ==========================================

if __name__ == "__main__":

    test_alerts = check_alerts(
        cpu=95,
        ram=45,
        disk=88,
        source="Kali Linux"
    )

    print("\nGenerated Alerts:")

    for alert in test_alerts:
        print(alert)

