"""
simulator.py
IoT sensor data simulator – called by Flask background thread every 30 s.
Writes new bin_status rows and raises alerts when fill_level > 80.
"""

import random
import threading
import time
from datetime import datetime

from database import get_db

_stop_event = threading.Event()
_thread: threading.Thread | None = None


# ── Public API ─────────────────────────────────────────────────────────────────

def start_simulator():
    global _thread
    if _thread and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_run, daemon=True, name="IoT-Simulator")
    _thread.start()
    print("[SIM] IoT simulator started (interval = 30 s).")


def stop_simulator():
    _stop_event.set()
    print("[SIM] IoT simulator stop requested.")


def simulate_once():
    """Force a single simulation tick (used by API endpoint)."""
    _tick()


# ── Internal ───────────────────────────────────────────────────────────────────

def _run():
    while not _stop_event.is_set():
        try:
            _tick()
        except Exception as exc:
            print(f"[SIM] Error during tick: {exc}")
        _stop_event.wait(timeout=30)


def _tick():
    conn = get_db()
    c    = conn.cursor()

    # Fetch latest fill level per bin
    c.execute("""
        SELECT b.id, b.capacity_kg,
               COALESCE(
                   (SELECT fill_level FROM bin_status
                    WHERE bin_id = b.id
                    ORDER BY recorded_at DESC LIMIT 1),
                   20
               ) AS current_fill
        FROM bins b
    """)
    bins = c.fetchall()

    now = datetime.now().isoformat()
    status_rows = []
    alert_rows  = []

    for row in bins:
        bin_id, capacity, current_fill = row["id"], row["capacity_kg"], row["current_fill"]

        # Simulate next fill level
        delta    = random.uniform(-2, 8)           # bins generally fill up
        new_fill = max(5.0, min(100.0, round(current_fill + delta, 1)))

        # Occasional collection event – reset fill to low
        if new_fill > 90 and random.random() < 0.35:
            new_fill = round(random.uniform(5, 15), 1)

        weight = round(new_fill * capacity / 100 * random.uniform(0.9, 1.1), 1)
        temp   = round(random.uniform(22, 40), 1)
        status_rows.append((bin_id, new_fill, weight, temp, now))

        # Raise alert if over threshold and no open alert already
        if new_fill > 80:
            c.execute("""
                SELECT COUNT(*) FROM alerts
                WHERE bin_id = ? AND is_resolved = 0
            """, (bin_id,))
            open_count = c.fetchone()[0]
            if open_count == 0:
                atype = "OVERFLOW" if new_fill >= 95 else "HIGH_FILL"
                msg   = (
                    "Bin at CRITICAL level – immediate collection required!"
                    if atype == "OVERFLOW"
                    else "Bin fill level above 80 % – collection needed soon."
                )
                severity = "CRITICAL" if atype == "OVERFLOW" else "HIGH"
                alert_rows.append((bin_id, atype, msg, severity, now))

    c.executemany(
        "INSERT INTO bin_status (bin_id, fill_level, weight_kg, temperature, recorded_at) VALUES (?,?,?,?,?)",
        status_rows
    )

    if alert_rows:
        c.executemany(
            "INSERT INTO alerts (bin_id, alert_type, message, severity, is_resolved, created_at) VALUES (?,?,?,?,0,?)",
            alert_rows
        )

    # Auto-resolve alerts for bins whose fill has dropped below 50
    c.execute("""
        UPDATE alerts SET is_resolved = 1, resolved_at = ?
        WHERE is_resolved = 0
          AND bin_id IN (
              SELECT bin_id FROM bin_status
              WHERE fill_level < 50
                AND recorded_at = ?
          )
    """, (now, now))

    conn.commit()
    conn.close()
    print(f"[SIM] Tick complete at {now} – {len(status_rows)} readings, {len(alert_rows)} new alerts.")
