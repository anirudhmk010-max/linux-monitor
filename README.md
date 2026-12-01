# 🖥️ Linux Monitor

**A Python-based Linux Server Monitoring Dashboard**

Linux Monitor is a server monitoring application designed to monitor local and remote Linux servers through a web-based dashboard. It uses Python, Flask, SSH, and SQLite to collect system metrics, monitor server health, and track alerts.

## 🚀 Features

- **Multi-Server Monitoring:** Monitor multiple Linux servers remotely using SSH.
- **CPU Monitoring:** Track CPU utilization.
- **RAM Monitoring:** Monitor memory usage.
- **Disk Monitoring:** Track disk space and usage.
- **Network Monitoring:** Collect network information.
- **Server Status:** Monitor remote server availability.
- **Alert Management:** Generate warnings and critical alerts.
- **Alert History:** Store alert and recovery events using SQLite.
- **Web Dashboard:** View monitoring information through a Flask dashboard.
- **Authentication:** Secure dashboard access with login authentication.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Flask | Web dashboard |
| SSH | Remote server monitoring |
| SQLite | Alert database |
| Linux | Server operating environment |
| HTML/CSS/JavaScript | Dashboard interface |
| Git & GitHub | Version control |

## 🏗️ Project Architecture

```text
                 LINUX MONITOR
                       |
             Flask Web Dashboard
                       |
                 Backend Layer
                       |
          +------------+------------+
          |            |            |
      Monitoring    SSH Module   Alert Manager
       Modules          |            |
          |             |         SQLite DB
          |             |
      Local Linux    Remote Servers
        Server       +-----------+
                     |           |
                   Ubuntu      Debian
```

## 📂 Project Structure

```text
linux-monitor/
│
├── backend/
│   ├── web_app.py
│   ├── main.py
│   ├── alert_database.py
│   ├── config_manager.py
│   └── report_generator.py
│
├── modules/
│   ├── cpu_monitor.py
│   ├── ram_monitor.py
│   ├── disk_monitor.py
│   ├── network_monitor.py
│   ├── process_monitor.py
│   ├── service_monitor.py
│   ├── ssh_monitor.py
│   ├── server_manager.py
│   └── alert_manager.py
│
├── config/
│   ├── monitor.ini
│   ├── servers.example.json
│   └── dashboard.env.example
│
├── database/
├── frontend/
├── reports/
├── scripts/
├── static/
├── templates/
│
└── PROJECT_PROGRESS.md
```

## ⚙️ Installation

### 1. Clone the repository

```bash
git clone https://github.com/anirudhmk010-max/linux-monitor.git
```

### 2. Enter the project directory

```bash
cd linux-monitor
```

### 3. Install Python dependencies

Install the dependencies required by the project. For example:

```bash
pip install Flask paramiko
```

Use your project's actual dependency list if additional packages are required.

### 4. Configure the dashboard

Copy the example configuration:

```bash
cp config/dashboard.env.example config/dashboard.env
```

Replace the placeholder values with your own dashboard username, password hash, and secret key.

### 5. Configure remote servers

```bash
cp config/servers.example.json config/servers.json
```

Add your remote Linux server IP addresses and SSH usernames.

Configure SSH authentication for the remote servers before enabling monitoring.

### 6. Start the application

```bash
python backend/web_app.py
```

Open your browser:

```text
http://127.0.0.1:5000
```

## 🔐 Security

- Dashboard authentication is required.
- Credentials and secret keys should remain private.
- SSH access must be configured securely.
- Private configuration files and databases are excluded from Git tracking.

**Never publish your actual passwords, secret keys, or private server configuration.**

## 🎯 Project Goals

This project was developed to gain practical experience in:

- Linux system administration
- Python automation
- Remote server management
- SSH configuration
- Flask web development
- Database integration
- Monitoring and alert management
- Git and GitHub workflows

## 👨‍💻 Author

**Anirudh**

Computer Science | Linux Administration | DevOps

GitHub: [@anirudhmk010-max](https://github.com/anirudhmk010-max)

---

⭐ If you find this project useful, consider giving it a star!
