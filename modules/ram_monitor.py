
def get_memory_info():
    memory = {}

    with open("/proc/meminfo", "r") as file:
        for line in file:
            key, value = line.split(":", 1)
            memory[key] = int(value.strip().split()[0])

    total = memory["MemTotal"]
    available = memory["MemAvailable"]
    used = total - available

    usage_percent = (used / total) * 100

    print("\n===== RAM MONITOR =====")
    print("Total RAM:", round(total / 1024, 2), "MB")
    print("Used RAM:", round(used / 1024, 2), "MB")
    print("Available RAM:", round(available / 1024, 2), "MB")
    print("RAM Usage:", round(usage_percent, 2), "%")
    print("=======================")

    return round(usage_percent, 2)


if __name__ == "__main__":
    get_memory_info()

