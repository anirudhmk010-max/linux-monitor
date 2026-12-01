import configparser
import os

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

CONFIG_FILE = os.path.join(
    PROJECT_ROOT, "config", "monitor.ini"
)

config = configparser.ConfigParser()


def load_config():
    if not os.path.exists(CONFIG_FILE):
        raise FileNotFoundError(
            "Configuration file not found: " + CONFIG_FILE
        )

    config.read(CONFIG_FILE)
    return config


def show_config():

    settings = load_config()

    print("\n===== LINUX MONITOR CONFIGURATION =====")

    print("Application:", settings["GENERAL"]["app_name"])
    print("Version:", settings["GENERAL"]["version"])

    print("\nWarning Thresholds:")
    print("CPU:", settings.getint("THRESHOLDS", "cpu_warning"), "%")
    print("RAM:", settings.getint("THRESHOLDS", "ram_warning"), "%")
    print("Disk:", settings.getint("THRESHOLDS", "disk_warning"), "%")

    print("\nReport Directory:",
          settings["REPORTS"]["report_directory"])

    print("=======================================")


if __name__ == "__main__":
    show_config()
