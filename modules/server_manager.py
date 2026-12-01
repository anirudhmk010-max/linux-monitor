
import os
import json
import re
import tempfile

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

SERVER_CONFIG = os.path.join(
    PROJECT_ROOT, "config", "servers.json"
)


def load_servers():
    """Load registered servers from JSON."""

    try:
        with open(SERVER_CONFIG, "r") as file:
            servers = json.load(file)

        return servers if isinstance(servers, list) else []

    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_servers(servers):
    """Save server list safely using atomic replacement."""

    config_dir = os.path.dirname(SERVER_CONFIG)
    os.makedirs(config_dir, exist_ok=True)

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=config_dir,
            delete=False
        ) as file:
            json.dump(servers, file, indent=4)
            file.flush()
            os.fsync(file.fileno())
            temp_path = file.name

        os.replace(temp_path, SERVER_CONFIG)

    except Exception:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        raise


def validate_server(name, host, username):
    """Validate server registration details."""

    if not all([name, host, username]):
        return False, "All fields are required."

    if len(name) > 50:
        return False, "Server name is too long."

    if not re.fullmatch(r"[a-zA-Z0-9_.-]+", username):
        return False, "Invalid SSH username."

    if len(username) > 32:
        return False, "SSH username is too long."

    if len(host) > 253 or not re.fullmatch(
        r"[a-zA-Z0-9.-]+", host
    ):
        return False, "Invalid server IP address or hostname."

    return True, "Validation successful."


def add_server(name, host, username):
    """Register a new server."""

    name = name.strip()
    host = host.strip()
    username = username.strip()

    valid, message = validate_server(name, host, username)

    if not valid:
        return False, message

    servers = load_servers()

    for server in servers:
        if (
            server.get("host") == host
            and server.get("username") == username
        ):
            return False, "This server is already registered."

    servers.append({
        "name": name,
        "host": host,
        "username": username
    })

    save_servers(servers)

    return True, "Server added successfully."


def remove_server(host):
    """Remove a registered server by host."""

    servers = load_servers()

    updated_servers = [
        server for server in servers
        if server.get("host") != host
    ]

    if len(updated_servers) == len(servers):
        return False, "Server not found."

    save_servers(updated_servers)

    return True, "Server removed successfully."

