import platform


def detect_distro():

    try:
        with open("/etc/os-release", "r") as file:
            os_info = {}

            for line in file:
                if "=" in line:
                    key, value = line.strip().split("=", 1)
                    os_info[key] = value.strip('"')

        name = os_info.get("NAME", "Unknown")
        version = os_info.get("VERSION", "Unknown")
        distro_id = os_info.get("ID", "unknown")

        print("\n===== LINUX DISTRIBUTION =====")
        print("Distribution:", name)
        print("Version:", version)
        print("Distribution ID:", distro_id)
        print("Architecture:", platform.machine())
        print("==============================")

        return distro_id

    except FileNotFoundError:
        print("Unable to detect Linux distribution.")
        return None


if __name__ == "__main__":
    detect_distro()
