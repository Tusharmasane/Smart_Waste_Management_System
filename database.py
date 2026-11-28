import sqlite3
import random
import hashlib
from datetime import datetime, timedelta

DB_PATH = "waste_mgmt.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    conn = get_db()
    c = conn.cursor()

    # ── Zones ──────────────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS zones (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT    NOT NULL UNIQUE,
            lat       REAL    NOT NULL,
            lng       REAL    NOT NULL,
            area_sqkm REAL    NOT NULL,
            population INTEGER NOT NULL
        )
    """)

    # ── Bins ───────────────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS bins (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            zone_id      INTEGER NOT NULL,
            bin_code     TEXT    NOT NULL UNIQUE,
            lat          REAL    NOT NULL,
            lng          REAL    NOT NULL,
            capacity_kg  REAL    NOT NULL DEFAULT 100,
            bin_type     TEXT    NOT NULL DEFAULT 'General',
            installed_on TEXT    NOT NULL,
            FOREIGN KEY (zone_id) REFERENCES zones(id)
        )
    """)

    # ── Bin Status (sensor readings) ───────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS bin_status (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            bin_id      INTEGER NOT NULL,
            fill_level  REAL    NOT NULL,
            weight_kg   REAL    NOT NULL,
            temperature REAL,
            recorded_at TEXT    NOT NULL,
            FOREIGN KEY (bin_id) REFERENCES bins(id)
        )
    """)

    # ── Alerts ─────────────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            bin_id      INTEGER NOT NULL,
            alert_type  TEXT    NOT NULL,
            message     TEXT    NOT NULL,
            severity    TEXT    NOT NULL DEFAULT 'HIGH',
            is_resolved INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL,
            resolved_at TEXT,
            FOREIGN KEY (bin_id) REFERENCES bins(id)
        )
    """)

    # ── Collection Log ─────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS collection_log (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            bin_id        INTEGER NOT NULL,
            vehicle_id    TEXT    NOT NULL,
            driver_name   TEXT    NOT NULL,
            collected_kg  REAL    NOT NULL,
            collected_at  TEXT    NOT NULL,
            zone_id       INTEGER NOT NULL,
            FOREIGN KEY (bin_id)  REFERENCES bins(id),
            FOREIGN KEY (zone_id) REFERENCES zones(id)
        )
    """)

    # ── Users ──────────────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT    NOT NULL UNIQUE,
            password   TEXT    NOT NULL,
            role       TEXT    NOT NULL DEFAULT 'viewer',
            full_name  TEXT    NOT NULL,
            email      TEXT    NOT NULL,
            created_at TEXT    NOT NULL
        )
    """)

    conn.commit()
    _seed_data(c, conn)
    conn.close()
    print("[DB] Database initialised successfully.")


# ── Seed ───────────────────────────────────────────────────────────────────────

def _seed_data(c, conn):
    # Skip if already seeded
    c.execute("SELECT COUNT(*) FROM zones")
    if c.fetchone()[0] > 0:
        print("[DB] Seed data already present – skipping.")
        return

    print("[DB] Seeding data …")

    # 1. Zones  (5 real Nagpur zones)
    zones = [
        ("North Nagpur",   21.1767, 79.0552, 42.3, 320000),
        ("South Nagpur",   21.1027, 79.0565, 38.1, 290000),
        ("East Nagpur",    21.1458, 79.1243, 35.7, 275000),
        ("West Nagpur",    21.1543, 78.9876, 40.2, 310000),
        ("Central Nagpur", 21.1458, 79.0882, 28.5, 410000),
    ]
    c.executemany(
        "INSERT INTO zones (name, lat, lng, area_sqkm, population) VALUES (?,?,?,?,?)",
        zones
    )

    # 2. Users
    users = [
        ("admin", hash_password("admin123"), "admin", "Tushar Masane", "admin@nagpur.gov.in"),
        ("supervisor", hash_password("sup123"),     "supervisor", "Tushar Masane",    "supervisor@nagpur.gov.in"),
        ("viewer",     hash_password("view123"),    "viewer",     "Tushar Masane",      "viewer@nagpur.gov.in"),
    ]
    now_str = datetime.now().isoformat()
    c.executemany(
        "INSERT INTO users (username, password, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
        [(u[0], u[1], u[2], u[3], u[4], now_str) for u in users]
    )

    # 3. Bins  (10 per zone = 50 total)
    random.seed(42)
    bin_types = ["General", "Recyclable", "Organic", "Hazardous"]
    drivers   = ["Suresh Yadav", "Mohan Deshmukh", "Vijay Kale",
                 "Ramesh Bonde", "Prakash Meshram", "Dinesh Thakre",
                 "Nilesh Raut",  "Santosh Gaikwad", "Anil Bhagat", "Ravi Wankhede"]
    vehicles  = ["NMC-TRK-01", "NMC-TRK-02", "NMC-TRK-03",
                 "NMC-TRK-04", "NMC-TRK-05"]

    zone_offsets = {
        1: (21.1767, 79.0552),
        2: (21.1027, 79.0565),
        3: (21.1458, 79.1243),
        4: (21.1543, 78.9876),
        5: (21.1458, 79.0882),
    }

    bin_rows = []
    for zone_id in range(1, 6):
        base_lat, base_lng = zone_offsets[zone_id]
        zone_name_code = ["N", "S", "E", "W", "C"][zone_id - 1]
        for b in range(1, 11):
            code    = f"BIN-{zone_name_code}{b:02d}"
            lat     = round(base_lat + random.uniform(-0.025, 0.025), 6)
            lng     = round(base_lng + random.uniform(-0.025, 0.025), 6)
            cap     = random.choice([80, 100, 120, 150])
            btype   = random.choice(bin_types)
            inst    = (datetime.now() - timedelta(days=random.randint(100, 500))).date().isoformat()
            bin_rows.append((zone_id, code, lat, lng, cap, btype, inst))

    c.executemany(
        "INSERT INTO bins (zone_id, bin_code, lat, lng, capacity_kg, bin_type, installed_on) VALUES (?,?,?,?,?,?,?)",
        bin_rows
    )

    # 4. Bin Status – 30 days × 4 readings per day per bin
    status_rows = []
    now = datetime.now()
    for day_offset in range(30, 0, -1):
        for bin_id in range(1, 51):
            for reading in range(4):  # 4 readings a day
                dt = now - timedelta(days=day_offset, hours=reading * 6)
                # simulate daily accumulation  resetting after collection
                base = 10 + (reading * 22) + random.uniform(-5, 15)
                fill = min(round(base + random.gauss(0, 4), 1), 100)
                fill = max(fill, 5)
                weight = round(fill * random.uniform(0.8, 1.2), 1)
                temp   = round(random.uniform(22, 38), 1)
                status_rows.append((bin_id, fill, weight, temp, dt.isoformat()))

    c.executemany(
        "INSERT INTO bin_status (bin_id, fill_level, weight_kg, temperature, recorded_at) VALUES (?,?,?,?,?)",
        status_rows
    )

    # 5. Alerts – generate for bins that went above 80 % in last 7 days
    c.execute("""
        SELECT DISTINCT bs.bin_id FROM bin_status bs
        WHERE bs.fill_level > 80
          AND bs.recorded_at > ?
    """, [(now - timedelta(days=7)).isoformat()])
    overflow_bins = [r[0] for r in c.fetchall()]

    alert_types = ["OVERFLOW", "HIGH_FILL", "SENSOR_ERROR"]
    alert_rows  = []
    for bin_id in overflow_bins[:25]:          # cap at 25 open alerts
        atype    = random.choice(alert_types)
        msg      = _alert_message(atype)
        severity = "CRITICAL" if atype == "OVERFLOW" else "HIGH"
        resolved = random.choice([0, 0, 1])
        created  = (now - timedelta(hours=random.randint(1, 72))).isoformat()
        res_at   = (now - timedelta(hours=random.randint(0, 5))).isoformat() if resolved else None
        alert_rows.append((bin_id, atype, msg, severity, resolved, created, res_at))

    c.executemany(
        "INSERT INTO alerts (bin_id, alert_type, message, severity, is_resolved, created_at, resolved_at) VALUES (?,?,?,?,?,?,?)",
        alert_rows
    )

    # 6. Collection Log – one collection per bin every 3 days
    clog_rows = []
    for day_offset in range(0, 30, 3):
        for bin_id in range(1, 51):
            zone_id = ((bin_id - 1) // 10) + 1
            dt      = now - timedelta(days=day_offset, hours=random.randint(6, 20))
            vehicle = random.choice(vehicles)
            driver  = random.choice(drivers)
            kg      = round(random.uniform(40, 130), 1)
            clog_rows.append((bin_id, vehicle, driver, kg, dt.isoformat(), zone_id))

    c.executemany(
        "INSERT INTO collection_log (bin_id, vehicle_id, driver_name, collected_kg, collected_at, zone_id) VALUES (?,?,?,?,?,?)",
        clog_rows
    )

    conn.commit()
    print("[DB] Seeding complete.")


def _alert_message(atype):
    msgs = {
        "OVERFLOW":     "Bin has exceeded 90% capacity – immediate collection required.",
        "HIGH_FILL":    "Bin fill level above 80% – schedule collection soon.",
        "SENSOR_ERROR": "Sensor reading anomaly detected – manual inspection needed.",
    }
    return msgs.get(atype, "Unknown alert condition.")


if __name__ == "__main__":
    init_db()
