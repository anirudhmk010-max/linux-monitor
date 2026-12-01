
import subprocess


def run_command(command):
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()

    except subprocess.CalledProcessError:
        return ""


def user_info():

    print("\n========== USER MONITOR ==========")

    # Display normal user accounts
    print("\nSystem User Accounts:\n")

    users = run_command(["getent", "passwd"])

    if users:
        for line in users.splitlines():
            fields = line.split(":")

            if len(fields) < 7:
                continue

            username = fields[0]
            uid = int(fields[2])
            gid = int(fields[3])
            home = fields[5]
            shell = fields[6]

            # Filter normal user accounts
            if 1000 <= uid < 65534:
                print(f"Username: {username}")
                print(f"UID: {uid}")
                print(f"GID: {gid}")
                print(f"Home Directory: {home}")
                print(f"Shell: {shell}")
                print("-------------------------")
    else:
        print("Unable to retrieve user accounts.")

    # Display logged-in users
    print("\nCurrently Logged-in Users:\n")

    logged_users = run_command(["who"])

    if logged_users:
        print(logged_users)
    else:
        print("No active login sessions found.")

    print("\n==================================")


if __name__ == "__main__":
    user_info()
