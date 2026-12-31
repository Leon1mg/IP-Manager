
# IP Manager

A minimalistic web application for managing IP addresses, ports, and logical network sections.

Built for homelab environments (Proxmox, Debian/Ubuntu LXC).

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![Flask](https://img.shields.io/badge/Flask-3.x-black)
![SQLite](https://img.shields.io/badge/SQLite-3-lightgrey)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- **IP Management** with hostname, port, protocol (`http` / `https`), description and status
- **Clickable IPs** – opens the service directly in the browser (`http://IP:PORT` or `https://...`)
- **Sections** with IP range (from – to) and custom color
- Automatic assignment of new IPs into the matching section
- Collapsible sections
- **Dashboard** with overview (Total, Used, Free, Reserved, With Port, Sections)
- **Change Log** (what was changed and when)
- Search & filter
- PDF export of the current view
- Dark mode UI (Bootstrap 5)
- Collapsible “New Entry” panel (state is remembered)
- Autostart via systemd

---

## Screenshots

> <img width="2872" height="1416" alt="image" src="https://github.com/user-attachments/assets/52be296d-b1ea-48ae-af02-7bebccef53e9" />
> <img width="1414" height="160" alt="Bildschirmfoto 2026-12-31 um 14 04 31" src="https://github.com/user-attachments/assets/221c14c7-f1f4-4020-9221-7acd6fe92707" />
> <img width="2820" height="330" alt="image" src="https://github.com/user-attachments/assets/617012f9-3edb-47d8-9fb8-dee308cf027a" />




---

## Tech Stack

- Python 3.11+
- Flask
- SQLite
- Bootstrap 5 + Bootstrap Icons
- fpdf2 (for PDF export)

---

## Project Structure

```
ipmanager/
├── app.py
├── requirements.txt
├── ipmanager.db          # created automatically
├── venv/
└── templates/
    ├── base.html
    ├── index.html
    ├── edit.html
    ├── edit_section.html
    └── log.html
```

---

## Installation

### 1. System packages

```bash
apt update && apt install python3-venv -y
```

### 2. Create project directory

```bash
mkdir -p /opt/ipmanager
cd /opt/ipmanager
```

### 3. Create virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install dependencies

Create `requirements.txt`:

```
flask
fpdf2
```

Then install:

```bash
pip install -r requirements.txt
```

### 5. Add application files

Place the following files in the project:

- `app.py`
- `templates/base.html`
- `templates/index.html`
- `templates/edit.html`
- `templates/edit_section.html`
- `templates/log.html`

### 6. Start the application

```bash
python app.py
```

The web interface will be available at:

```
http://SERVER-IP:8000
```

---

## Autostart with systemd

Create the service file:

```bash
nano /etc/systemd/system/ipmanager.service
```

Content:

```ini
[Unit]
Description=IP Manager Flask Web Application
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/ipmanager
Environment="PATH=/opt/ipmanager/venv/bin"
ExecStart=/opt/ipmanager/venv/bin/python /opt/ipmanager/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start the service:

```bash
systemctl daemon-reload
systemctl enable ipmanager.service
systemctl start ipmanager.service
systemctl status ipmanager.service
```

Useful commands:

```bash
systemctl restart ipmanager
systemctl stop ipmanager
journalctl -u ipmanager -f
```

---

## Usage

### Add an IP

- Enter IP address, optional hostname, port, protocol, description and status
- The IP is automatically placed into the matching section (if one exists)

### Create a Section

- Switch to **New Section**
- Enter a name, IP range (from – to) and choose a color
- Sections are collapsible and highlighted with the selected color

### Clickable IPs

- Clicking an IP opens `http://IP:PORT` (or `https://...`) in a new browser tab

### Other features

- Search across IP, hostname, port and description
- Filter by status (`used`, `free`, `reserved`)
- PDF export of the current filtered view
- Full change log available under **Log**

---

## Notes

- The SQLite database (`ipmanager.db`) is created automatically on first start
- When updating from an older version, delete `ipmanager.db` once so the new database schema is created
- Protocol defaults to `http` (can be changed to `https`)
- The “New Entry” panel remembers whether it was open or collapsed

---

## License

MIT License – feel free to use, modify and share.
```
