import shutil


def disk_info():

    total, used, free = shutil.disk_usage("/")

    usage_percent = (used / total) * 100

    disk_data = {
        "total": round(total / (1024 ** 3), 2),
        "used": round(used / (1024 ** 3), 2),
        "free": round(free / (1024 ** 3), 2),
        "usage": round(usage_percent, 2)
    }

    print("\n===== DISK MONITOR =====")
    print("Total Disk:", disk_data["total"], "GB")
    print("Used Disk:", disk_data["used"], "GB")
    print("Free Disk:", disk_data["free"], "GB")
    print("Disk Usage:", disk_data["usage"], "%")
    print("========================")

    return disk_data


if __name__ == "__main__":
    disk_info()
