import os
import sys
import secrets
from datetime import datetime, timedelta

from flask import Flask, jsonify, render_template_string, request, redirect, url_for, session
from werkzeug.security import check_password_hash


# ==========================================
# PROJECT CONFIGURATION
# ==========================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

sys.path.insert(0, PROJECT_ROOT)

SERVER_CONFIG = os.path.join(
    PROJECT_ROOT, "config", "servers.json"
)


# ==========================================
# IMPORT MONITORING MODULES
# ==========================================

from modules.cpu_monitor import cpu_usage
from modules.ram_monitor import get_memory_info
from modules.disk_monitor import disk_info
from modules.network_monitor import network_info
from modules.ssh_monitor import get_remote_metrics

from modules.server_manager import (
    load_servers,
    add_server,
    remove_server,
    validate_server
)

from modules.alert_manager import (
    check_alerts,
    check_server_status
)

from backend.alert_database import (
    initialize_database,
    save_alert,
    get_alert_history,
    get_alert_statistics,
    load_active_alerts,
    upsert_active_alert,
    delete_active_alert,
    delete_source_active_alerts
)


# ==========================================
# FLASK APPLICATION
# ==========================================

app = Flask(__name__)


# ==========================================
# DASHBOARD AUTHENTICATION CONFIGURATION
# ==========================================

AUTH_CONFIG = os.path.join(PROJECT_ROOT, "config", "dashboard.env")


def load_auth_config(path):
    """Load KEY=VALUE settings from config/dashboard.env."""
    if not os.path.isfile(path):
        raise RuntimeError(
            "Missing config/dashboard.env. Create it before starting Linux Monitor."
        )

    values = {}
    with open(path, "r", encoding="utf-8") as config_file:
        for raw_line in config_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")

    required = ("DASHBOARD_USERNAME", "DASHBOARD_PASSWORD_HASH", "SECRET_KEY")
    missing = [key for key in required if not values.get(key)]
    if missing:
        raise RuntimeError("Missing settings in dashboard.env: " + ", ".join(missing))
    return values


AUTH_VALUES = load_auth_config(AUTH_CONFIG)
app.secret_key = AUTH_VALUES["SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Set True only after HTTPS is configured.
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)

DASHBOARD_USERNAME = AUTH_VALUES["DASHBOARD_USERNAME"]
DASHBOARD_PASSWORD_HASH = AUTH_VALUES["DASHBOARD_PASSWORD_HASH"]

LOGIN_PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
    <meta name="csrf-token" content="{{ csrf_token }}">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Linux Monitor Login</title>
<style>
* { box-sizing: border-box; }
body { margin:0; min-height:100vh; display:grid; place-items:center;
       background:#101820; color:white; font-family:Arial,sans-serif; padding:20px; }
.login-box { width:100%; max-width:380px; padding:30px; background:#1c2935;
             border:1px solid #34495e; border-radius:12px; }
h1 { color:#00ffae; font-size:24px; }
label { display:block; margin-top:18px; }
input { width:100%; padding:12px; margin-top:7px; background:#101820;
        color:white; border:1px solid #34495e; border-radius:6px; }
button { width:100%; margin-top:22px; padding:12px; background:#00a878;
         color:white; border:0; border-radius:6px; cursor:pointer; }
.error { color:#ff7777; margin-top:15px; }
</style>
</head>
<body>
<form class="login-box" method="POST" action="{{ url_for('login') }}">
<h1>LINUX MONITOR</h1>
<p>Sign in to access the monitoring dashboard.</p>
<input type="hidden" name="csrf_token" value="{{ csrf_token }}">
<label for="username">Username</label>
<input id="username" name="username" type="text" autocomplete="username" required autofocus>
<label for="password">Password</label>
<input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">Login</button>
{% if error %}<p class="error">{{ error }}</p>{% endif %}
</form>
</body>
</html>
"""


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

initialize_database()


# ==========================================
# ALERT STORAGE
# ==========================================

# Restore active alerts from SQLite whenever Flask starts.
active_alerts = load_active_alerts()


def update_source_alerts(source, new_alerts):
    """
    Update alerts belonging to one server.

    Active state is stored in SQLite so it survives Flask restarts.
    New alerts and severity changes are written to alert history.
    Recovery events are recorded when an alert disappears.
    """

    global active_alerts

    previous_alerts = [
        alert for alert in active_alerts
        if alert["source"] == source
    ]

    other_alerts = [
        alert for alert in active_alerts
        if alert["source"] != source
    ]

    updated_alerts = []

    for alert in new_alerts:

        previous = next(
            (
                old for old in previous_alerts
                if old["resource"] == alert["resource"]
            ),
            None
        )

        if previous and previous["severity"] == alert["severity"]:

            # Same alert is still active: preserve its original timestamp.
            alert["timestamp"] = previous["timestamp"]

        else:

            # New alert or severity change: record a new history event.
            save_alert(
                alert,
                event_type="ALERT"
            )

            # Reset the old active row when severity changes so its
            # timestamp reflects the new severity event.
            if previous:
                delete_active_alert(source, alert["resource"])

        # Persist the latest active state in SQLite.
        upsert_active_alert(alert)

        updated_alerts.append(alert)


    # ======================================
    # RECOVERY EVENT DETECTION
    # ======================================

    current_resources = {
        alert["resource"] for alert in new_alerts
    }

    for previous in previous_alerts:

        if previous["resource"] not in current_resources:

            recovery = {
                "source": source,
                "resource": previous["resource"],
                "severity": "INFO",
                "value": previous.get("value"),
                "threshold": previous.get("threshold"),
                "message": (
                    f"{previous['resource']} usage has returned "
                    f"to normal on {source}."
                ),
                "timestamp": datetime.now().astimezone().isoformat()
            }

            save_alert(
                recovery,
                event_type="RECOVERY"
            )

            # Remove the recovered alert from persistent active state.
            delete_active_alert(source, previous["resource"])


    # Keep other servers' alerts and this server's current alerts.
    active_alerts = other_alerts + updated_alerts


def clear_unregistered_server_alerts(registered_sources):
    """
    Remove active alerts for servers that are no longer registered.
    Also remove their persistent active state from SQLite.
    """

    global active_alerts

    unregistered_sources = {
        alert["source"]
        for alert in active_alerts
        if (
            alert["source"] != "Kali Linux"
            and alert["source"] not in registered_sources
        )
    }

    for source in unregistered_sources:
        delete_source_active_alerts(source)

    active_alerts = [
        alert for alert in active_alerts
        if (
            alert["source"] == "Kali Linux"
            or alert["source"] in registered_sources
        )
    ]


# ==========================================
# DASHBOARD HTML
# ==========================================

DASHBOARD = """

<!DOCTYPE html>

<html>

<head>

    <title>Linux Monitor Dashboard</title>

    <meta charset="UTF-8">

    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <style>

        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 25px;
            background: #101820;
            color: white;
            font-family: Arial, sans-serif;
        }

        header {
            margin-bottom: 30px;
        }

        header h1 {
            color: #00ffae;
            margin-bottom: 5px;
        }

        header p {
            color: #aaa;
        }

        .status {
            color: #00ffae;
        }

        .dashboard {
            display: grid;
            grid-template-columns: repeat(
                auto-fit,
                minmax(220px, 1fr)
            );
            gap: 20px;
        }

        .card {
            background: #1c2935;
            padding: 25px;
            border-radius: 12px;
            border: 1px solid #34495e;
            overflow-wrap: anywhere;
        }

        .card h2 {
            color: #00ffae;
            font-size: 18px;
        }

        .value {
            font-size: 32px;
            font-weight: bold;
            margin-top: 15px;
        }

        .details {
            margin-top: 30px;
        }

        .details h2 {
            color: #00ffae;
        }

        pre {
            background: #1c2935;
            padding: 20px;
            border-radius: 10px;
            color: #ddd;
            white-space: pre-wrap;
            overflow-wrap: anywhere;
            overflow-x: auto;
        }

        .network-card {
            background: #1c2935;
            padding: 20px;
            border-radius: 10px;
            margin-bottom: 20px;
        }

        .online {
            color: #00ffae;
            font-weight: bold;
        }

        .offline {
            color: #ff5555;
            font-weight: bold;
        }

        .server-card {
            min-width: 0;
        }

        .server-card p {
            line-height: 1.5;
        }

        /* SERVER MANAGEMENT */

        .management-panel {
            background: #1c2935;
            padding: 25px;
            border-radius: 12px;
            margin-top: 30px;
            border: 1px solid #34495e;
        }

        .management-panel h2 {
            color: #00ffae;
        }

        .management-panel input {
            padding: 12px;
            margin: 8px 5px 8px 0;
            background: #101820;
            color: white;
            border: 1px solid #34495e;
            border-radius: 6px;
            max-width: 100%;
        }

        button {
            padding: 12px 18px;
            background: #00a878;
            color: white;
            border: none;
            border-radius: 6px;
            cursor: pointer;
            margin: 5px;
        }

        button:hover {
            background: #00cc91;
        }

        .remove-button {
            background: #c0392b;
        }

        .remove-button:hover {
            background: #e74c3c;
        }

        #management-message {
            margin-top: 15px;
            font-weight: bold;
        }

        /* ALERT MANAGEMENT */

        .alert-card {
            background: #1c2935;
            padding: 20px;
            border-radius: 10px;
            border-left: 5px solid #ff5555;
            margin-bottom: 15px;
            overflow-wrap: anywhere;
        }

        .warning-alert {
            border-left-color: #ffaa00;
        }

        .critical-alert {
            border-left-color: #ff3333;
        }

        .recovery-alert {
            border-left-color: #00ffae;
        }

        .alert-time {
            color: #999;
            font-size: 12px;
        }

        .no-alerts {
            color: #00ffae;
            font-weight: bold;
        }

        footer {
            margin-top: 40px;
            color: #777;
            text-align: center;
        }

    </style>

</head>


<body>


<header>

    <h1>LINUX MONITOR</h1>

    <p>Centralized Linux System Monitoring Dashboard</p>

    <p class="status">● Monitoring Active</p>
    <p><a href="{{ url_for('logout') }}" style="color:#00ffae;">Logout</a></p>

    <p>
        Hostname:
        <span id="hostname">Loading...</span>
    </p>

</header>


<!-- ======================================
     LOCAL KALI MONITORING
======================================= -->

<div class="details">

    <h2>Local Server - Kali Linux</h2>

</div>


<div class="dashboard">

    <div class="card">

        <h2>CPU Usage</h2>

        <div class="value" id="cpu">Loading...</div>

    </div>


    <div class="card">

        <h2>RAM Usage</h2>

        <div class="value" id="ram">Loading...</div>

    </div>


    <div class="card">

        <h2>Disk Usage</h2>

        <div class="value" id="disk">Loading...</div>

    </div>


    <div class="card">

        <h2>Internet</h2>

        <div class="value" id="internet">Loading...</div>

    </div>

</div>


<!-- ======================================
     LOCAL DISK INFORMATION
======================================= -->

<div class="details">

    <h2>Local Disk Information</h2>

    <div class="network-card">

        <p>Total Disk: <span id="total">Loading...</span> GB</p>

        <p>Used Disk: <span id="used">Loading...</span> GB</p>

        <p>Free Disk: <span id="free">Loading...</span> GB</p>

    </div>

</div>


<!-- ======================================
     LOCAL NETWORK INFORMATION
======================================= -->

<div class="details">

    <h2>Local Network Information</h2>

    <div class="network-card">

        <p>
            Hostname:
            <span id="network_hostname">Loading...</span>
        </p>

        <p>
            IP Address:
            <span id="ip">Loading...</span>
        </p>

    </div>


    <h2>Network Interfaces</h2>

    <pre id="interfaces">Loading...</pre>


    <h2>Routing Table</h2>

    <pre id="routes">Loading...</pre>

</div>


<!-- ======================================
     SYSTEM ALERTS
======================================= -->

<div class="details">

    <h2>System Alerts</h2>

    <div id="alert-summary" class="network-card">
        Checking system health...
    </div>

    <div id="alert-container">

    </div>

</div>


<!-- ======================================
     PERSISTENT ALERT HISTORY
======================================= -->

<div class="details">

    <h2>Persistent Alert History</h2>

    <div id="history-container">

        Loading alert history...

    </div>

</div>


<!-- ======================================
     SERVER MANAGEMENT
======================================= -->

<div class="management-panel">

    <h2>Server Management</h2>

    <p>Register and manage remote Linux servers.</p>

    <input
        type="text"
        id="server-name"
        placeholder="Server Name"
    >

    <input
        type="text"
        id="server-host"
        placeholder="Server IP / Hostname"
    >

    <input
        type="text"
        id="server-username"
        placeholder="SSH Username"
    >

    <br>

    <button onclick="testConnection()">
        Test SSH Connection
    </button>

    <button onclick="addNewServer()">
        Add Server
    </button>

    <p id="management-message"></p>

</div>


<!-- ======================================
     REMOTE SERVER MONITORING
======================================= -->

<div class="details">

    <h2>Remote Servers</h2>

    <p>Monitoring connected Linux servers through SSH.</p>

    <div id="remote-servers" class="dashboard">

        <div class="card">
            Connecting to remote servers...
        </div>

    </div>

</div>


<footer>

    Linux Monitor | Version 1.0

</footer>


<script>


// ==========================================
// LOCAL SYSTEM METRICS
// ==========================================

async function updateMetrics() {

    try {

        const response = await fetch("/api/metrics");

        if (!response.ok) {
            throw new Error("Metrics request failed");
        }

        const data = await response.json();

        document.getElementById("cpu").innerText =
            data.cpu + "%";

        document.getElementById("ram").innerText =
            data.ram + "%";

        document.getElementById("disk").innerText =
            data.disk.usage + "%";

        document.getElementById("total").innerText =
            data.disk.total;

        document.getElementById("used").innerText =
            data.disk.used;

        document.getElementById("free").innerText =
            data.disk.free;

    }

    catch (error) {

        console.error("Local Metrics Error:", error);

    }

}


// ==========================================
// LOCAL NETWORK INFORMATION
// ==========================================

async function updateNetwork() {

    try {

        const response = await fetch("/api/network");

        if (!response.ok) {
            throw new Error("Network request failed");
        }

        const data = await response.json();

        document.getElementById("hostname").innerText =
            data.hostname;

        document.getElementById("network_hostname").innerText =
            data.hostname;

        document.getElementById("ip").innerText =
            data.ip_address;

        document.getElementById("internet").innerText =
            data.internet;

        document.getElementById("interfaces").innerText =
            data.interfaces;

        document.getElementById("routes").innerText =
            data.routing_table;

    }

    catch (error) {

        console.error("Network Error:", error);

    }

}


// ==========================================
// REMOTE SERVER MONITORING
// ==========================================

async function updateRemoteServers() {

    const container =
        document.getElementById("remote-servers");

    try {

        const response = await fetch("/api/remote-metrics");

        if (!response.ok) {
            throw new Error("Remote monitoring request failed");
        }

        const servers = await response.json();

        container.replaceChildren();

        if (servers.length === 0) {

            container.textContent =
                "No remote servers configured.";

            return;

        }

        servers.forEach(server => {

            const card = document.createElement("div");

            card.className = "card server-card";


            const heading = document.createElement("h2");

            heading.textContent = server.name;

            card.appendChild(heading);


            const removeButton =
                document.createElement("button");

            removeButton.textContent = "Remove Server";

            removeButton.className = "remove-button";

            removeButton.onclick = function() {
                deleteServer(server.host);
            };

            card.appendChild(removeButton);


            if (server.status === "Online") {

                const data = server.server;

                const status = document.createElement("p");

                status.className = "online";

                status.textContent = "● Online";

                card.appendChild(status);


                const details = [

                    ["Hostname", data.hostname],

                    ["IP Address", server.host],

                    ["Operating System", data.os],

                    ["CPU Usage", data.cpu + "%"],

                    ["RAM Usage", data.ram + "%"],

                    ["Disk Usage", data.disk.usage + "%"],

                    ["Total Disk", data.disk.total + " GB"],

                    ["Used Disk", data.disk.used + " GB"],

                    ["Free Disk", data.disk.free + " GB"]

                ];


                details.forEach(item => {

                    const paragraph =
                        document.createElement("p");

                    paragraph.textContent =
                        item[0] + ": " + item[1];

                    card.appendChild(paragraph);

                });

            }

            else {

                const error = document.createElement("p");

                error.className = "offline";

                error.textContent =
                    "● " + server.status + ": " +
                    (server.error || "Connection failed");

                card.appendChild(error);

            }

            container.appendChild(card);

        });

    }

    catch (error) {

        console.error("Remote Server Error:", error);

        container.textContent =
            "Unable to retrieve remote server information.";

    }

}


// ==========================================
// SERVER MANAGEMENT
// ==========================================

function getServerDetails() {

    return {

        name: document.getElementById("server-name").value.trim(),

        host: document.getElementById("server-host").value.trim(),

        username: document.getElementById("server-username").value.trim()

    };

}


// ==========================================
// TEST SSH CONNECTION
// ==========================================

async function testConnection() {

    const server = getServerDetails();

    const message =
        document.getElementById("management-message");

    message.textContent = "Testing SSH connection...";

    message.style.color = "#ffffff";

    try {

        const response = await fetch("/api/test-connection", {

            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]').content
            },

            body: JSON.stringify(server)

        });

        const data = await response.json();

        message.textContent = data.message;

        message.style.color =
            data.success ? "#00ffae" : "#ff5555";

    }

    catch (error) {

        message.textContent = "Connection test failed.";

        message.style.color = "#ff5555";

    }

}


// ==========================================
// ADD NEW SERVER
// ==========================================

async function addNewServer() {

    const server = getServerDetails();

    const message =
        document.getElementById("management-message");

    message.textContent = "Registering server...";

    message.style.color = "#ffffff";

    try {

        const response = await fetch("/api/add-server", {

            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]').content
            },

            body: JSON.stringify(server)

        });

        const data = await response.json();

        message.textContent = data.message;

        message.style.color =
            data.success ? "#00ffae" : "#ff5555";

        if (data.success) {

            document.getElementById("server-name").value = "";

            document.getElementById("server-host").value = "";

            document.getElementById("server-username").value = "";

            updateRemoteServers();

        }

    }

    catch (error) {

        message.textContent = "Unable to add server.";

        message.style.color = "#ff5555";

    }

}


// ==========================================
// REMOVE SERVER
// ==========================================

async function deleteServer(host) {

    if (!confirm("Remove this server from Linux Monitor?")) {
        return;
    }

    try {

        const response = await fetch("/api/remove-server", {

            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "X-CSRF-Token": document.querySelector('meta[name="csrf-token"]').content
            },

            body: JSON.stringify({
                host: host
            })

        });

        const data = await response.json();

        alert(data.message);

        if (data.success) {

            updateRemoteServers();

            updateAlerts();

        }

    }

    catch (error) {

        alert("Unable to remove server.");

    }

}


// ==========================================
// SYSTEM ALERT DISPLAY
// ==========================================

async function updateAlerts() {

    const container =
        document.getElementById("alert-container");

    const summary =
        document.getElementById("alert-summary");

    try {

        const response = await fetch("/api/alerts");

        if (!response.ok) {
            throw new Error("Alert request failed");
        }

        const data = await response.json();

        container.replaceChildren();

        if (data.active.length === 0) {

            summary.textContent =
                "All monitored servers are healthy.";

            summary.className =
                "network-card no-alerts";

            return;

        }

        summary.textContent =
            data.active.length + " active alert(s) detected.";

        summary.className =
            "network-card offline";


        data.active.forEach(alert => {

            const card = document.createElement("div");

            card.className =
                "alert-card " +
                (
                    alert.severity === "CRITICAL"
                    ? "critical-alert"
                    : "warning-alert"
                );


            const heading = document.createElement("h3");

            heading.textContent =
                alert.severity + " - " + alert.resource;


            const message = document.createElement("p");

            message.textContent = alert.message;


            const source = document.createElement("p");

            source.textContent =
                "Server: " + alert.source;


            const timestamp = document.createElement("p");

            timestamp.className = "alert-time";

            timestamp.textContent =
                "Time: " + alert.timestamp;


            card.appendChild(heading);

            card.appendChild(message);

            card.appendChild(source);

            card.appendChild(timestamp);

            container.appendChild(card);

        });

    }

    catch (error) {

        console.error("Alert Error:", error);

        summary.textContent =
            "Unable to retrieve system alerts.";

    }

}


// ==========================================
// PERSISTENT ALERT HISTORY
// ==========================================

async function updateAlertHistory() {

    const container =
        document.getElementById("history-container");

    try {

        const response = await fetch("/api/alert-history");

        if (!response.ok) {
            throw new Error("History request failed");
        }

        const history = await response.json();

        container.replaceChildren();

        if (history.length === 0) {

            container.textContent =
                "No historical alerts found.";

            return;

        }

        history.forEach(event => {

            const card = document.createElement("div");

            if (event.event_type === "RECOVERY") {

                card.className =
                    "alert-card recovery-alert";

            }

            else if (event.severity === "CRITICAL") {

                card.className =
                    "alert-card critical-alert";

            }

            else {

                card.className =
                    "alert-card warning-alert";

            }


            const heading = document.createElement("h3");

            heading.textContent =
                event.event_type + " - " +
                event.resource + " - " +
                event.severity;


            const message = document.createElement("p");

            message.textContent = event.message;


            const source = document.createElement("p");

            source.textContent =
                "Server: " + event.source;


            const timestamp = document.createElement("p");

            timestamp.className = "alert-time";

            timestamp.textContent =
                "Time: " + event.timestamp;


            card.appendChild(heading);

            card.appendChild(message);

            card.appendChild(source);

            card.appendChild(timestamp);

            container.appendChild(card);

        });

    }

    catch (error) {

        console.error("Alert History Error:", error);

        container.textContent =
            "Unable to retrieve alert history.";

    }

}


// ==========================================
// AUTOMATIC REFRESH
// ==========================================

updateMetrics();

updateNetwork();

updateRemoteServers();

updateAlerts();

updateAlertHistory();


setInterval(updateMetrics, 5000);

setInterval(updateNetwork, 30000);

setInterval(updateRemoteServers, 10000);

setInterval(updateAlerts, 5000);

setInterval(updateAlertHistory, 10000);


</script>

</body>

</html>

"""


# ==========================================
# DASHBOARD ROUTE
# ==========================================

# ==========================================
# AUTHENTICATION AND CSRF PROTECTION
# ==========================================

@app.before_request
def protect_dashboard():
    # Allow the unauthenticated login route without session CSRF validation.
    # Authenticated POST requests remain protected by the CSRF check below.
    if request.endpoint == "login":
        return None

    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)

    if not session.get("authenticated"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Authentication required."}), 401
        return redirect(url_for("login"))

    now = datetime.now().timestamp()
    last_seen = session.get("last_seen", now)

    if now - last_seen > 30 * 60:
        session.clear()
        if request.path.startswith("/api/"):
            return jsonify({"error": "Session expired. Please log in again."}), 401
        return redirect(url_for("login"))

    session["last_seen"] = now
    session.permanent = True

    if request.method == "POST":
        submitted = (
            request.headers.get("X-CSRF-Token")
            or request.form.get("csrf_token")
        )
        expected = session.get("csrf_token")

        if (
            not expected
            or not submitted
            or not secrets.compare_digest(submitted, expected)
        ):
            return jsonify({"error": "Invalid CSRF token."}), 400

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("authenticated"):
        return redirect(url_for("home"))

    error = None

    # The before_request handler normally creates this token.
    # Keep this fallback so the login page can still render safely.
    csrf_token = session.get("csrf_token")
    if not csrf_token:
        csrf_token = secrets.token_urlsafe(32)
        session["csrf_token"] = csrf_token

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        try:
            username_ok = secrets.compare_digest(
                username, DASHBOARD_USERNAME
            )
            password_ok = check_password_hash(
                DASHBOARD_PASSWORD_HASH, password
            )
        except (ValueError, TypeError):
            # A plain password was likely pasted into the hash setting,
            # or the stored hash is malformed. Avoid a 500 response.
            app.logger.exception(
                "Invalid DASHBOARD_PASSWORD_HASH configuration"
            )
            username_ok = False
            password_ok = False
            error = (
                "Dashboard password configuration is invalid. "
                "Generate a new password hash and update dashboard.env."
            )

        if username_ok and password_ok:
            session.clear()
            session["authenticated"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            session["last_seen"] = datetime.now().timestamp()
            session.permanent = True
            return redirect(url_for("home"))

        if error is None:
            error = "Incorrect username or password."

    return render_template_string(
        LOGIN_PAGE,
        error=error,
        csrf_token=session.get("csrf_token", csrf_token)
    )


# ==========================================
# LOGOUT ROUTE
# ==========================================

@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


# ==========================================
# HOME / DASHBOARD ROUTE
# ==========================================

@app.route("/")
def home():

    if not session.get("authenticated"):
        return redirect(url_for("login"))

    return render_template_string(
        DASHBOARD,
        csrf_token=session.get("csrf_token", "")
    )

# ==========================================
# LOCAL SYSTEM METRICS API
# ==========================================

@app.route("/api/metrics")
def metrics():

    try:

        cpu = cpu_usage()

        ram = get_memory_info()

        disk = disk_info()

        local_alerts = check_alerts(
            cpu,
            ram,
            disk["usage"],
            source="Kali Linux"
        )

        update_source_alerts(
            "Kali Linux",
            local_alerts
        )

        return jsonify({

            "cpu": cpu,

            "ram": ram,

            "disk": disk

        })

    except Exception:

        app.logger.exception("Local metrics error")

        return jsonify({
            "error": "Unable to collect local metrics."
        }), 500


# ==========================================
# LOCAL NETWORK API
# ==========================================

@app.route("/api/network")
def network():

    try:

        data = network_info()

        return jsonify(data)

    except Exception:

        app.logger.exception("Network monitoring error")

        return jsonify({
            "error": "Unable to collect network information."
        }), 500


# ==========================================
# REMOTE SERVER API
# ==========================================

@app.route("/api/remote-metrics")
def remote_metrics():

    servers = load_servers()

    results = []

    registered_sources = {
        server["name"] for server in servers
    }

    all_remote_alerts = []

    for server in servers:

        try:

            data = get_remote_metrics(
                server["host"],
                server["username"]
            )

            if data.get("status") == "Online":

                remote = data["server"]

                server_alerts = check_alerts(
                    remote["cpu"],
                    remote["ram"],
                    remote["disk"]["usage"],
                    source=server["name"]
                )

            else:

                server_alert = check_server_status(
                    server["name"],
                    data.get("status", "Offline")
                )

                server_alerts = (
                    [server_alert]
                    if server_alert
                    else []
                )

            all_remote_alerts.extend(server_alerts)

            results.append({

                "name": server["name"],

                "host": server["host"],

                **data

            })

        except Exception:

            app.logger.exception(
                "Remote monitoring failed for %s",
                server.get("name", "Unknown")
            )

            server_alert = check_server_status(
                server.get("name", "Unknown"),
                "Error"
            )

            if server_alert:
                all_remote_alerts.append(server_alert)

            results.append({

                "name": server.get("name", "Unknown"),

                "host": server.get("host", ""),

                "status": "Error",

                "error": "Remote monitoring failed."

            })


    # Update each registered server's alert state.
    for server in servers:

        source = server["name"]

        source_alerts = [
            alert for alert in all_remote_alerts
            if alert["source"] == source
        ]

        update_source_alerts(
            source,
            source_alerts
        )


    # Remove alerts belonging to unregistered servers.
    clear_unregistered_server_alerts(
        registered_sources
    )

    return jsonify(results)


# ==========================================
# SYSTEM ALERTS API
# ==========================================

@app.route("/api/alerts")
def get_alerts():

    return jsonify({

        "active": active_alerts,

        "total_active": len(active_alerts)

    })


# ==========================================
# PERSISTENT ALERT HISTORY API
# ==========================================

@app.route("/api/alert-history")
def alert_history_api():

    history = get_alert_history(limit=100)

    return jsonify(history)


# ==========================================
# ALERT STATISTICS API
# ==========================================

@app.route("/api/alert-statistics")
def alert_statistics_api():

    statistics = get_alert_statistics()

    if not statistics:
        return jsonify({"error": "Unable to retrieve alert statistics."}), 500

    return jsonify(statistics)


# ==========================================
# TEST SSH CONNECTION API
# ==========================================

@app.route("/api/test-connection", methods=["POST"])
def test_connection():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "")

    host = data.get("host", "")

    username = data.get("username", "")

    if not all(
        isinstance(value, str)
        for value in [name, host, username]
    ):

        return jsonify({
            "success": False,
            "message": "Invalid server details."
        }), 400


    valid, message = validate_server(
        name.strip(),
        host.strip(),
        username.strip()
    )

    if not valid:

        return jsonify({
            "success": False,
            "message": message
        }), 400


    result = get_remote_metrics(
        host.strip(),
        username.strip()
    )

    if result.get("status") == "Online":

        return jsonify({
            "success": True,
            "message": "SSH connection successful!"
        })


    return jsonify({
        "success": False,
        "message": "SSH connection failed. Check authentication and network."
    }), 400


# ==========================================
# ADD SERVER API
# ==========================================

@app.route("/api/add-server", methods=["POST"])
def register_server():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "")

    host = data.get("host", "")

    username = data.get("username", "")

    if not all(
        isinstance(value, str)
        for value in [name, host, username]
    ):

        return jsonify({
            "success": False,
            "message": "Invalid server details."
        }), 400


    name = name.strip()

    host = host.strip()

    username = username.strip()


    valid, message = validate_server(
        name,
        host,
        username
    )

    if not valid:

        return jsonify({
            "success": False,
            "message": message
        }), 400


    # Verify SSH before registration.

    result = get_remote_metrics(
        host,
        username
    )

    if result.get("status") != "Online":

        return jsonify({
            "success": False,
            "message": "SSH connection failed. Server was not added."
        }), 400


    success, message = add_server(
        name,
        host,
        username
    )

    return jsonify({

        "success": success,

        "message": message

    }), 200 if success else 400


# ==========================================
# REMOVE SERVER API
# ==========================================

@app.route("/api/remove-server", methods=["POST"])
def unregister_server():

    data = request.get_json(silent=True) or {}

    host = data.get("host", "")

    if not isinstance(host, str) or not host.strip():

        return jsonify({
            "success": False,
            "message": "Server host is required."
        }), 400


    success, message = remove_server(
        host.strip()
    )

    return jsonify({

        "success": success,

        "message": message

    }), 200 if success else 404


# ==========================================
# APPLICATION START
# ==========================================

if __name__ == "__main__":

    print("\\n================================")

    print("       LINUX MONITOR WEB")

    print("================================")

    print("Project:", PROJECT_ROOT)

    print("Server configuration:", SERVER_CONFIG)

    print("Starting Flask Server...")

    app.run(

        host="0.0.0.0",

        port=5000,

        debug=False,

        use_reloader=False

    )

