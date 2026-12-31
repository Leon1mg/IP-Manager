from flask import Flask, render_template, request, redirect, url_for, make_response
import sqlite3
import ipaddress
import os
from fpdf import FPDF
from datetime import datetime

DB_PATH = "ipmanager.db"
app = Flask(__name__)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT UNIQUE,
            hostname TEXT,
            port INTEGER,
            protocol TEXT DEFAULT 'http',
            description TEXT,
            status TEXT NOT NULL DEFAULT 'used',
            created_at TEXT,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            ip_from TEXT NOT NULL,
            ip_to TEXT NOT NULL,
            color TEXT DEFAULT '#3a3a3a',
            position INTEGER DEFAULT 0,
            created_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS changelog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            action TEXT,
            details TEXT
        )
    """)
    conn.commit()
    conn.close()

def log_change(action, details):
    conn = get_db()
    conn.execute(
        "INSERT INTO changelog (timestamp, action, details) VALUES (?, ?, ?)",
        (datetime.now().strftime("%d.%m.%Y %H:%M:%S"), action, details)
    )
    conn.commit()
    conn.close()

def ip_to_int(ip_str):
    try:
        return int(ipaddress.IPv4Address(ip_str))
    except:
        return 0

def get_section_for_ip(ip_str, sections):
    ip_int = ip_to_int(ip_str)
    for sec in sections:
        if ip_to_int(sec["ip_from"]) <= ip_int <= ip_to_int(sec["ip_to"]):
            return sec
    return None

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()

    conn = get_db()

    # Sections laden
    sections = conn.execute("SELECT * FROM sections ORDER BY position, id").fetchall()

    # IPs laden
    sql = "SELECT * FROM ips WHERE 1=1"
    params = []
    if q:
        sql += " AND (ip LIKE ? OR hostname LIKE ? OR description LIKE ? OR CAST(port AS TEXT) LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like, like])
    if status:
        sql += " AND status = ?"
        params.append(status)

    all_ips = conn.execute(sql, params).fetchall()
    all_ips = sorted(all_ips, key=lambda r: ip_to_int(r["ip"]))

    # IPs den Bereichen zuordnen
    grouped = {sec["id"]: [] for sec in sections}
    ungrouped = []

    for ip in all_ips:
        sec = get_section_for_ip(ip["ip"], sections)
        if sec:
            grouped[sec["id"]].append(ip)
        else:
            ungrouped.append(ip)

    # Stats
    stats = {
        "total": conn.execute("SELECT COUNT(*) FROM ips").fetchone()[0],
        "used": conn.execute("SELECT COUNT(*) FROM ips WHERE status='used'").fetchone()[0],
        "free": conn.execute("SELECT COUNT(*) FROM ips WHERE status='free'").fetchone()[0],
        "reserved": conn.execute("SELECT COUNT(*) FROM ips WHERE status='reserved'").fetchone()[0],
        "with_port": conn.execute("SELECT COUNT(*) FROM ips WHERE port IS NOT NULL").fetchone()[0],
    }
    recent_logs = conn.execute("SELECT * FROM changelog ORDER BY id DESC LIMIT 6").fetchall()
    conn.close()

    return render_template(
        "index.html",
        sections=sections,
        grouped=grouped,
        ungrouped=ungrouped,
        q=q,
        status=status,
        stats=stats,
        recent_logs=recent_logs
    )

@app.route("/add", methods=["POST"])
def add_ip():
    ip = request.form.get("ip", "").strip()
    hostname = request.form.get("hostname", "").strip()
    port = request.form.get("port", "").strip()
    protocol = request.form.get("protocol", "http").strip() or "http"
    description = request.form.get("description", "").strip()
    status = request.form.get("status", "used").strip() or "used"

    try:
        ipaddress.ip_address(ip)
    except ValueError:
        return "Ungültige IP-Adresse", 400

    port_val = int(port) if port else None
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    try:
        conn.execute(
            """INSERT INTO ips (ip, hostname, port, protocol, description, status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (ip, hostname, port_val, protocol, description, status, now, now)
        )
        conn.commit()
        log_change("IP hinzugefügt", f"{ip}" + (f":{port}" if port else "") + f" ({status})")
    except sqlite3.IntegrityError:
        conn.close()
        return "IP existiert bereits", 400
    conn.close()
    return redirect(url_for("index"))

@app.route("/add_section", methods=["POST"])
def add_section():
    name = request.form.get("name", "").strip()
    ip_from = request.form.get("ip_from", "").strip()
    ip_to = request.form.get("ip_to", "").strip()
    color = request.form.get("color", "#3a3a3a").strip()

    if not name or not ip_from or not ip_to:
        return "Alle Felder müssen ausgefüllt sein", 400

    try:
        ipaddress.ip_address(ip_from)
        ipaddress.ip_address(ip_to)
    except ValueError:
        return "Ungültige IP-Adresse im Bereich", 400

    if ip_to_int(ip_from) > ip_to_int(ip_to):
        return "Von-IP muss kleiner oder gleich Bis-IP sein", 400

    conn = get_db()
    max_pos = conn.execute("SELECT MAX(position) FROM sections").fetchone()[0] or 0
    conn.execute(
        "INSERT INTO sections (name, ip_from, ip_to, color, position, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (name, ip_from, ip_to, color, max_pos + 1, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()
    log_change("Bereich hinzugefügt", f"{name} ({ip_from} – {ip_to})")
    return redirect(url_for("index"))

@app.route("/edit/<int:ip_id>", methods=["GET", "POST"])
def edit_ip(ip_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM ips WHERE id = ?", (ip_id,)).fetchone()
    if not row:
        conn.close()
        return "IP nicht gefunden", 404

    if request.method == "POST":
        ip = request.form.get("ip", "").strip()
        hostname = request.form.get("hostname", "").strip()
        port = request.form.get("port", "").strip()
        protocol = request.form.get("protocol", "http").strip() or "http"
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "used").strip() or "used"

        try:
            ipaddress.ip_address(ip)
        except ValueError:
            conn.close()
            return "Ungültige IP-Adresse", 400

        port_val = int(port) if port else None
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        try:
            conn.execute(
                """UPDATE ips SET ip=?, hostname=?, port=?, protocol=?, description=?, status=?, updated_at=?
                   WHERE id=?""",
                (ip, hostname, port_val, protocol, description, status, now, ip_id)
            )
            conn.commit()
            log_change("IP bearbeitet", f"{ip}" + (f":{port}" if port else ""))
        except sqlite3.IntegrityError:
            conn.close()
            return "IP existiert bereits", 400
        conn.close()
        return redirect(url_for("index"))

    conn.close()
    return render_template("edit.html", ip=row)

@app.route("/edit_section/<int:sec_id>", methods=["GET", "POST"])
def edit_section(sec_id):
    conn = get_db()
    sec = conn.execute("SELECT * FROM sections WHERE id = ?", (sec_id,)).fetchone()
    if not sec:
        conn.close()
        return "Bereich nicht gefunden", 404

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        ip_from = request.form.get("ip_from", "").strip()
        ip_to = request.form.get("ip_to", "").strip()
        color = request.form.get("color", "#3a3a3a").strip()

        try:
            ipaddress.ip_address(ip_from)
            ipaddress.ip_address(ip_to)
        except ValueError:
            conn.close()
            return "Ungültige IP-Adresse", 400

        conn.execute(
            "UPDATE sections SET name=?, ip_from=?, ip_to=?, color=? WHERE id=?",
            (name, ip_from, ip_to, color, sec_id)
        )
        conn.commit()
        conn.close()
        log_change("Bereich bearbeitet", name)
        return redirect(url_for("index"))

    conn.close()
    return render_template("edit_section.html", section=sec)

@app.route("/delete/<int:ip_id>", methods=["POST"])
def delete_ip(ip_id):
    conn = get_db()
    row = conn.execute("SELECT ip FROM ips WHERE id = ?", (ip_id,)).fetchone()
    if row:
        conn.execute("DELETE FROM ips WHERE id = ?", (ip_id,))
        conn.commit()
        log_change("IP gelöscht", row["ip"])
    conn.close()
    return redirect(url_for("index"))

@app.route("/delete_section/<int:sec_id>", methods=["POST"])
def delete_section(sec_id):
    conn = get_db()
    sec = conn.execute("SELECT name FROM sections WHERE id = ?", (sec_id,)).fetchone()
    if sec:
        conn.execute("DELETE FROM sections WHERE id = ?", (sec_id,))
        conn.commit()
        log_change("Bereich gelöscht", sec["name"])
    conn.close()
    return redirect(url_for("index"))

@app.route("/log")
def show_log():
    conn = get_db()
    logs = conn.execute("SELECT * FROM changelog ORDER BY id DESC LIMIT 200").fetchall()
    conn.close()
    return render_template("log.html", logs=logs)

@app.route("/export/pdf")
def export_pdf():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()

    conn = get_db()
    sql = "SELECT * FROM ips WHERE 1=1"
    params = []
    if q:
        sql += " AND (ip LIKE ? OR hostname LIKE ? OR description LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])
    if status:
        sql += " AND status = ?"
        params.append(status)

    rows = conn.execute(sql, params).fetchall()
    conn.close()
    rows = sorted(rows, key=lambda r: ip_to_int(r["ip"]))

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "IP Manager - Export", ln=True, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 8, f"Erstellt am: {datetime.now().strftime('%d.%m.%Y %H:%M')}", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(40, 40, 40)
    pdf.set_text_color(255, 255, 255)
    col_w = [40, 45, 20, 25, 80, 25]
    headers = ["IP", "Hostname", "Port", "Protokoll", "Beschreibung", "Status"]
    for i, h in enumerate(headers):
        pdf.cell(col_w[i], 8, h, border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(0, 0, 0)
    fill = False
    for row in rows:
        pdf.set_fill_color(245, 245, 245) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(col_w[0], 7, row["ip"] or "", border=1, fill=True)
        pdf.cell(col_w[1], 7, (row["hostname"] or "")[:25], border=1, fill=True)
        pdf.cell(col_w[2], 7, str(row["port"] or ""), border=1, fill=True, align="C")
        pdf.cell(col_w[3], 7, row["protocol"] or "http", border=1, fill=True, align="C")
        pdf.cell(col_w[4], 7, (row["description"] or "")[:40], border=1, fill=True)
        pdf.cell(col_w[5], 7, row["status"] or "", border=1, fill=True, align="C")
        pdf.ln()
        fill = not fill

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    pdf.cell(0, 6, f"Anzahl Einträge: {len(rows)}", ln=True)

    response = make_response(pdf.output())
    response.headers["Content-Type"] = "application/pdf"
    response.headers["Content-Disposition"] = 'attachment; filename="ip-export.pdf"'
    return response

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000, debug=True)
