import time

def get_cpu_times():

    with open("/proc/stat", "r") as file:
        cpu = file.readline().split()

    values = list(map(int, cpu[1:]))

    idle = values[3] + values[4]

    total = sum(values)

    return total, idle


def cpu_usage():

    previous_total, previous_idle = get_cpu_times()

    time.sleep(1)

    current_total, current_idle = get_cpu_times()

    total_difference = current_total - previous_total

    idle_difference = current_idle - previous_idle

    if total_difference == 0:
        return 0.0

    usage = (
        (total_difference - idle_difference)
        / total_difference
    ) * 100

    return round(usage, 2)


if __name__ == "__main__":

    print("\n===== CPU MONITOR =====")

    print("CPU Usage:", cpu_usage(), "%")

    print("=======================")
