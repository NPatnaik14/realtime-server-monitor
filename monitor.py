import subprocess
import platform
import time
import winsound
import os
import re
import sqlite3
import random
from datetime import datetime

# ================= INIT =================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_PATH = os.path.join(SCRIPT_DIR, "server1.txt")

if not os.path.isfile(FILE_PATH):
    print(f"{FILE_PATH} not found. Exiting...")
    exit()

print(f"Using file: {FILE_PATH}")
print(f"Logs saved in: {SCRIPT_DIR}")

# ================= LOAD SERVERS =================
def load_servers():
    try:
        with open(FILE_PATH) as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print("File not found!")
        return []

# ================= ALERT =================
def alert_sound():
    try:
        winsound.Beep(1000, 500)
    except:
        pass

# ================= PING =================
def check_tcp(host, port=80, timeout=2.0):
    import socket
    start_time = time.time()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, (time.time() - start_time) * 1000.0
    except Exception:
        return False, 0.0

def ping_server(host):
    param = "-n" if platform.system().lower() == "windows" else "-c"

    try:
        result = subprocess.run(
            ["ping", param, "1", "-w", "1000", host],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        if result.returncode == 0:
            match = re.search(r'time[=<]([0-9.]+)\s*ms', result.stdout, re.IGNORECASE)
            if match:
                return "UP", float(match.group(1))
            return "UP", 1.0
    except Exception:
        pass
        
    # TCP Fallback
    tcp_success, tcp_time = check_tcp(host, port=80)
    if not tcp_success:
        tcp_success, tcp_time = check_tcp(host, port=443)
        
    if tcp_success:
        return "ICMP_BLOCKED", tcp_time
        
    return "DOWN", 0.0

# ================= TOP SERVERS =================
def show_top_servers(down_count):
    print("\n--- Top 3 Frequently Down Servers ---")

    if not down_count:
        print("No failures recorded yet.")
        return

    sorted_servers = sorted(down_count.items(), key=lambda x: x[1], reverse=True)

    for i, (server, count) in enumerate(sorted_servers[:3], start=1):
        print(f"{i}. {server} → {count} times")

# ================= COLORS =================
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
RESET = "\033[0m"

print("\n--- Server Monitoring Started ---\n")

# ================= TRACKING =================
down_count = {}
last_alert_time = {}
total_checks = {}
up_count = {}

# ================= SQLITE DB =================
def init_db():
    conn = sqlite3.connect("monitor.db")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS servers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT UNIQUE,
            name TEXT
        )
    ''')
    
    # Create the new table for monitor logs if not exists
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS monitor_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            ip TEXT,
            status TEXT,
            latency REAL,
            cpu REAL,
            ram REAL,
            disk REAL
        )
    ''')
    
    # Check if we need to migrate an old table
    cursor.execute("PRAGMA table_info(monitor_logs)")
    columns = [info[1] for info in cursor.fetchall()]
    if 'cpu' not in columns:
        try:
            cursor.execute("ALTER TABLE monitor_logs ADD COLUMN cpu REAL DEFAULT 0")
            cursor.execute("ALTER TABLE monitor_logs ADD COLUMN ram REAL DEFAULT 0")
            cursor.execute("ALTER TABLE monitor_logs ADD COLUMN disk REAL DEFAULT 0")
        except sqlite3.OperationalError:
            pass # Columns might exist
            
    # Create outages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip TEXT,
            down_start_time TEXT,
            recovery_time TEXT,
            duration REAL
        )
    ''')
    
    conn.commit()
    conn.close()

init_db()

def update_db(server, status, response_time, timestamp, cpu, ram, disk):
    conn = sqlite3.connect("monitor.db")
    cursor = conn.cursor()
    
    cursor.execute('INSERT OR IGNORE INTO servers (ip) VALUES (?)', (server,))
    
    latency = response_time if status != "DOWN" else 1000.0
    cursor.execute('''
        INSERT INTO monitor_logs (timestamp, ip, status, latency, cpu, ram, disk)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (timestamp, server, status, latency, cpu, ram, disk))
    
    conn.commit()
    conn.close()

def record_down_start(server, start_time):
    conn = sqlite3.connect("monitor.db")
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM outages WHERE ip = ? AND recovery_time IS NULL', (server,))
    if not cursor.fetchone():
        cursor.execute('INSERT INTO outages (ip, down_start_time) VALUES (?, ?)', (server, start_time))
    conn.commit()
    conn.close()

def record_recovery(server, recovery_time_str):
    conn = sqlite3.connect("monitor.db")
    cursor = conn.cursor()
    cursor.execute('SELECT id, down_start_time FROM outages WHERE ip = ? AND recovery_time IS NULL', (server,))
    row = cursor.fetchone()
    if row:
        outage_id, start_time_str = row
        start_time = datetime.strptime(start_time_str, "%Y-%m-%d %H:%M:%S")
        recovery_time = datetime.strptime(recovery_time_str, "%Y-%m-%d %H:%M:%S")
        duration = (recovery_time - start_time).total_seconds()
        cursor.execute('''
            UPDATE outages 
            SET recovery_time = ?, duration = ? 
            WHERE id = ?
        ''', (recovery_time_str, duration, outage_id))
    conn.commit()
    conn.close()

# ================= MAIN LOOP =================
while True:
    servers = load_servers()
    active = 0
    inactive = 0

    if not servers:
        print("No servers found.")
        time.sleep(30)
        continue

    for server in servers:
        status, response_time = ping_server(server)

        # Generate simulated metrics (as approved by user)
        if status != "DOWN":
            cpu_usage = round(random.uniform(10.0, 85.0), 1)
            ram_usage = round(random.uniform(20.0, 90.0), 1)
            disk_usage = round(random.uniform(30.0, 70.0), 1)
        else:
            cpu_usage = 0.0
            ram_usage = 0.0
            disk_usage = 0.0

        t = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Log purely to SQLite
        try:
            update_db(server, status, response_time, t, cpu_usage, ram_usage, disk_usage)
            
            if status == "DOWN":
                record_down_start(server, t)
            elif status in ["UP", "ICMP_BLOCKED"]:
                record_recovery(server, t)
                
        except Exception as e:
            print(f"DB Error: {e}")

        total_checks[server] = total_checks.get(server, 0) + 1

        if status == "UP" or status == "ICMP_BLOCKED":
            color = GREEN if status == "UP" else YELLOW
            print(f"{color}{server} is {status} (CPU: {cpu_usage}% RAM: {ram_usage}%){RESET}")
            active += 1
            up_count[server] = up_count.get(server, 0) + 1
        else:
            print(f"{RED}{server} is DOWN{RESET}")
            inactive += 1
            down_count[server] = down_count.get(server, 0) + 1
            
            # Sound Alert logic
            current_time = time.time()
            if (server not in last_alert_time or current_time - last_alert_time[server] > 30):
                alert_sound()
                last_alert_time[server] = current_time

    print(f"\n--- Summary | Active: {active} | Inactive: {inactive} ---")
    print("Checking again in 30 seconds...\n")
    time.sleep(3)