
import os
import sys
import platform
import socket
import shutil

# Add project root to Python path
PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)
sys.path.insert(0, PROJECT_ROOT)

# Import monitoring modules
from modules.cpu_monitor import cpu_usage
from modules.ram_monitor import get_memory_info
from modules.network_monitor import network_info
from modules.distro_detector import detect_distro
from modules.package_manager import detect_package_manager
from modules.process_monitor import process_info
from modules.service_monitor import service_info
from modules.user_monitor import user_info
from modules.alert_manager import check_alerts

from backend.logger_config import logger


def system_info():

    print("\n========== SYSTEM INFORMATION ==========")
    print("Hostname:", socket.gethostname())
    print("Operating System:", platform.system())
    print("Distribution:", platform.platform())
    print("Architecture:", platform.machine())
    print("========================================")


def disk_info():

    total, used, free = shutil.disk_usage("/")

    print("\n========== DISK MONITOR ==========")
    print("Total:", round(total / (1024 ** 3), 2), "GB")
    print("Used:", round(used / (1024 ** 3), 2), "GB")
    print("Free:", round(free / (1024 ** 3), 2), "GB")
    print("=================================")

    usage_percent = (used / total) * 100

    return round(usage_percent, 2)


def main():

    logger.info("Linux Monitor started")

    print("\n################################")
    print("       LINUX MONITOR")
    print("################################")

    print("\n===== PLATFORM INFORMATION =====")

    try:

        # Distribution detection
        distro_id = detect_distro()
        detect_package_manager(distro_id)

        # System information
        system_info()
        logger.info("System information retrieved")

        # CPU monitoring
        cpu_value = cpu_usage()

        print("\nCPU Usage:", cpu_value, "%")
        logger.info("CPU monitoring completed")

        # RAM monitoring
        ram_value = get_memory_info()
        logger.info("RAM monitoring completed")

        # Disk monitoring
        disk_value = disk_info()
        logger.info("Disk monitoring completed")

        # Network monitoring
        network_info()
        logger.info("Network monitoring completed")

        # Process monitoring
        process_info()
        logger.info("Process monitoring completed")

        # Service monitoring
        service_info()
        logger.info("Service monitoring completed")

        # User monitoring
        user_info()
        logger.info("User monitoring completed")

        # Resource threshold alerts
        check_alerts(
            cpu_value,
            ram_value,
            disk_value
        )

        logger.info("Resource alert checking completed")
        logger.info("Linux Monitor completed successfully")


    except Exception as error:

        logger.exception("Monitoring failed: %s", error)
        print("\nMonitoring encountered an error:", error)

        raise

    print("\n######## MONITORING COMPLETE ########")


if __name__ == "__main__":
    main()
