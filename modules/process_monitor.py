import subprocess


def process_info():

    print("\n========== PROCESS MONITOR ==========")

    result = subprocess.run(
        ["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%cpu"],
        capture_output=True,
        text=True
    )

    processes = result.stdout.splitlines()

    print("\nTop 10 Processes by CPU Usage:\n")

    for process in processes[:11]:
        print(process)

    print("\n=====================================")


if __name__ == "__main__":
    process_info()
