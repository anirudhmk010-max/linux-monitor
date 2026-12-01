import socket
import socket
import subprocess


def run_command(command):

    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    return result.stdout.strip()


def network_info():

    hostname = socket.gethostname()

    ip_address = run_command(["hostname", "-I"])

    interfaces = run_command(["ip", "-br", "addr"])

    routing_table = run_command(["ip", "route"])

    result = subprocess.run(
        ["ping", "-c", "2", "-W", "2", "1.1.1.1"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    internet = (
        "Connected"
        if result.returncode == 0
        else "Not reachable"
    )

    network_data = {
        "hostname": hostname,
        "ip_address": ip_address,
        "interfaces": interfaces,
        "routing_table": routing_table,
        "internet": internet
    }

    return network_data


if __name__ == "__main__":

    data = network_info()

    print("\n===== NETWORK MONITOR =====")
    print("Hostname:", data["hostname"])
    print("IP Address:", data["ip_address"])
    print("Network Interfaces:\n", data["interfaces"])
    print("Routing Table:\n", data["routing_table"])
    print("Internet:", data["internet"])
    print("===========================")
