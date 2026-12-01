import subprocess
import json
import base64


def get_remote_metrics(host, username):

    remote_script = """
import os
import time
import json
import shutil
import socket

# CPU monitoring
def read_cpu():
    with open("/proc/stat") as file:
        values = list(map(int, file.readline().split()[1:]))

    idle = values[3] + values[4]
    total = sum(values)

    return total, idle


previous_total, previous_idle = read_cpu()

time.sleep(1)

current_total, current_idle = read_cpu()

total_diff = current_total - previous_total
idle_diff = current_idle - previous_idle

cpu = 0

if total_diff:
    cpu = round(
        ((total_diff - idle_diff) / total_diff) * 100, 2
    )


# RAM monitoring
memory = {}

with open("/proc/meminfo") as file:
    for line in file:
        key, value = line.split(":", 1)
        memory[key] = int(value.strip().split()[0])

total_ram = memory["MemTotal"]
available_ram = memory["MemAvailable"]
used_ram = total_ram - available_ram

ram = round((used_ram / total_ram) * 100, 2)


# Disk monitoring
total_disk, used_disk, free_disk = shutil.disk_usage("/")

disk = {
    "total": round(total_disk / (1024 ** 3), 2),
    "used": round(used_disk / (1024 ** 3), 2),
    "free": round(free_disk / (1024 ** 3), 2),
    "usage": round((used_disk / total_disk) * 100, 2)
}


# System information
hostname = socket.gethostname()

with open("/etc/os-release") as file:
    os_info = {}

    for line in file:
        if "=" in line:
            key, value = line.strip().split("=", 1)
            os_info[key] = value.strip('"')

result = {
    "hostname": hostname,
    "os": os_info.get("PRETTY_NAME", "Unknown"),
    "cpu": cpu,
    "ram": ram,
    "disk": disk
}

print(json.dumps(result))
"""

    encoded_script = base64.b64encode(
        remote_script.encode()
    ).decode()

    command = (
        f"python3 -c "
        f"\"import base64; exec(base64.b64decode('{encoded_script}'))\""
    )

    try:

        result = subprocess.run(
            [
                "ssh",
                "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=5",
                f"{username}@{host}",
                command
            ],
            capture_output=True,
            text=True,
            timeout=20
        )

        if result.returncode != 0:

            return {
                "status": "Offline",
                "error": result.stderr.strip()
            }

        data = json.loads(result.stdout)

        return {
            "status": "Online",
            "server": data
        }

    except subprocess.TimeoutExpired:

        return {
            "status": "Offline",
            "error": "Connection timed out"
        }

    except Exception as error:

        return {
            "status": "Error",
            "error": str(error)
        }


if __name__ == "__main__":

    data = get_remote_metrics(
        "192.168.1.11",
        "anu"
    )

    print("\n===== REMOTE SERVER MONITOR =====")
    print(json.dumps(data, indent=4))
