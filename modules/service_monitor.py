import subprocess


def service_info():

    print("\n========== SERVICE MONITOR ==========")

    result = subprocess.run(
        ["systemctl", "list-units", "--type=service",
         "--state=running", "--no-pager", "--no-legend"],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print("Unable to retrieve service information.")
        print(result.stderr)
        return

    services = result.stdout.strip()

    if services:
        print("\nCurrently Running Services:\n")
        print(services)
    else:
        print("No running services found.")

    print("\n=====================================")


if __name__ == "__main__":
    service_info()

