"""
app.py  –  Smart Waste Management System
Run:  python app.py
Open: http://localhost:5000
"""

import csv
import io
import json
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, jsonify, redirect, render_template,
                   request, session, url_for)
from flask_cors import CORS

from database import get_db, hash_password, init_db
from ml_model import (get_zone_trend_chart_data, predict_all_zones,
                      train_and_predict)
from simulator import simulate_once, start_simulator

# ── App setup ──────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = "nmc_waste_secret_2024_xyz"
CORS(app)

# ── Init DB + simulator on first start ────────────────────────────────────────
with app.app_context():
    init_db()
    start_simulator()


# ══════════════════════════════════════════════════════════════════════════════
#  Auth helpers
# ══════════════════════════════════════════════════════════════════════════════

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if session.get("role") not in roles:
                return jsonify({"error": "Unauthorised"}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


# ══════════════════════════════════════════════════════════════════════════════
#  Auth routes
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/", methods=["GET"])
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        c    = conn.cursor()
        c.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = c.fetchone()
        conn.close()
        if user and user["password"] == hash_password(password):
            session["user_id"]   = user["id"]
            session["username"]  = user["username"]
            session["role"]      = user["role"]
            session["full_name"] = user["full_name"]
            return redirect(url_for("dashboard"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ══════════════════════════════════════════════════════════════════════════════
#  Page routes
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


@app.route("/zones")
@login_required
def zones():
    return render_template("zones.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


@app.route("/alerts")
@login_required
def alerts():
    return render_template("alerts.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


@app.route("/map")
@login_required
def map_view():
    return render_template("map.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


@app.route("/reports")
@login_required
def reports():
    return render_template("reports.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


@app.route("/collection")
@login_required
def collection():
    return render_template("collection.html",
                           user=session.get("full_name"),
                           role=session.get("role"))


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Dashboard KPIs
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/dashboard/kpis")
@login_required
def api_dashboard_kpis():
    conn = get_db()
    c    = conn.cursor()

    c.execute("SELECT COUNT(*) FROM bins")
    total_bins = c.fetchone()[0]

    c.execute("""
        SELECT b.id, bs.fill_level
        FROM bins b
        JOIN bin_status bs ON bs.bin_id = b.id
        WHERE bs.recorded_at = (
            SELECT MAX(recorded_at) FROM bin_status WHERE bin_id = b.id
        )
    """)
    latest = c.fetchall()
    overflow_bins  = sum(1 for r in latest if r["fill_level"] > 80)
    critical_bins  = sum(1 for r in latest if r["fill_level"] > 95)
    avg_fill       = round(sum(r["fill_level"] for r in latest) / len(latest), 1) if latest else 0
    efficiency_pct = round((1 - overflow_bins / total_bins) * 100, 1) if total_bins else 0

    c.execute("SELECT COUNT(*) FROM alerts WHERE is_resolved = 0")
    open_alerts = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM collection_log WHERE DATE(collected_at) = DATE('now')")
    today_collections = c.fetchone()[0]

    c.execute("SELECT SUM(collected_kg) FROM collection_log WHERE DATE(collected_at) = DATE('now')")
    today_kg = c.fetchone()[0] or 0

    conn.close()
    return jsonify({
        "total_bins":        total_bins,
        "overflow_bins":     overflow_bins,
        "critical_bins":     critical_bins,
        "avg_fill":          avg_fill,
        "efficiency_pct":    efficiency_pct,
        "open_alerts":       open_alerts,
        "today_collections": today_collections,
        "today_kg":          round(today_kg, 1),
    })


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Map data
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/map/bins")
@login_required
def api_map_bins():
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT b.id, b.bin_code, b.lat, b.lng, b.bin_type, b.capacity_kg,
               z.name AS zone_name,
               COALESCE((
                   SELECT fill_level FROM bin_status
                   WHERE bin_id = b.id ORDER BY recorded_at DESC LIMIT 1
               ), 0) AS fill_level,
               COALESCE((
                   SELECT recorded_at FROM bin_status
                   WHERE bin_id = b.id ORDER BY recorded_at DESC LIMIT 1
               ), '') AS last_reading
        FROM bins b JOIN zones z ON b.zone_id = z.id
        ORDER BY b.id
    """)
    rows = c.fetchall()
    conn.close()

    bins = []
    for r in rows:
        fill = r["fill_level"]
        color = "green" if fill < 50 else ("orange" if fill < 80 else "red")
        bins.append({
            "id":           r["id"],
            "code":         r["bin_code"],
            "lat":          r["lat"],
            "lng":          r["lng"],
            "bin_type":     r["bin_type"],
            "capacity_kg":  r["capacity_kg"],
            "zone":         r["zone_name"],
            "fill_level":   round(fill, 1),
            "color":        color,
            "last_reading": r["last_reading"],
        })
    return jsonify(bins)


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Zones analysis
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/zones/summary")
@login_required
def api_zones_summary():
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT z.id, z.name, z.area_sqkm, z.population,
               COUNT(b.id)              AS bin_count,
               AVG(latest.fill_level)  AS avg_fill,
               MAX(latest.fill_level)  AS max_fill,
               SUM(CASE WHEN latest.fill_level > 80 THEN 1 ELSE 0 END) AS overflow_count
        FROM zones z
        JOIN bins b ON b.zone_id = z.id
        JOIN (
            SELECT bin_id,
                   fill_level,
                   ROW_NUMBER() OVER (PARTITION BY bin_id ORDER BY recorded_at DESC) AS rn
            FROM bin_status
        ) latest ON latest.bin_id = b.id AND latest.rn = 1
        GROUP BY z.id
        ORDER BY z.id
    """)
    rows = c.fetchall()
    conn.close()
    result = [dict(r) for r in rows]
    for r in result:
        r["avg_fill"]  = round(r["avg_fill"]  or 0, 1)
        r["max_fill"]  = round(r["max_fill"]  or 0, 1)
        r["efficiency"]= round((1 - r["overflow_count"] / r["bin_count"]) * 100, 1) if r["bin_count"] else 100
    return jsonify(result)


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Alerts
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/alerts")
@login_required
def api_alerts():
    resolved_filter = request.args.get("resolved", "0")
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT a.id, a.alert_type, a.message, a.severity, a.is_resolved,
               a.created_at, a.resolved_at,
               b.bin_code, b.lat, b.lng,
               z.name AS zone_name
        FROM alerts a
        JOIN bins b ON a.bin_id = b.id
        JOIN zones z ON b.zone_id = z.id
        WHERE a.is_resolved = ?
        ORDER BY a.created_at DESC
        LIMIT 200
    """, (int(resolved_filter),))
    rows = c.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/alerts/resolve/<int:alert_id>", methods=["POST"])
@login_required
@role_required("admin", "supervisor")
def api_resolve_alert(alert_id):
    conn = get_db()
    conn.execute(
        "UPDATE alerts SET is_resolved = 1, resolved_at = ? WHERE id = ?",
        (datetime.now().isoformat(), alert_id)
    )
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Collection Log
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/collection")
@login_required
def api_collection():
    page     = int(request.args.get("page", 1))
    per_page = int(request.args.get("per_page", 50))
    offset   = (page - 1) * per_page

    conn = get_db()
    c    = conn.cursor()
    c.execute("SELECT COUNT(*) FROM collection_log")
    total = c.fetchone()[0]

    c.execute("""
        SELECT cl.id, cl.vehicle_id, cl.driver_name, cl.collected_kg,
               cl.collected_at,
               b.bin_code,
               z.name AS zone_name
        FROM collection_log cl
        JOIN bins b ON cl.bin_id = b.id
        JOIN zones z ON cl.zone_id = z.id
        ORDER BY cl.collected_at DESC
        LIMIT ? OFFSET ?
    """, (per_page, offset))
    rows = c.fetchall()
    conn.close()
    return jsonify({"total": total, "page": page, "data": [dict(r) for r in rows]})


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  ML & Charts
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/ml/forecast")
@login_required
def api_ml_forecast():
    zone_id = request.args.get("zone_id", type=int)
    data    = train_and_predict(zone_id=zone_id)
    return jsonify(data)


@app.route("/api/ml/all_zones_forecast")
@login_required
def api_all_zones_forecast():
    return jsonify(predict_all_zones())


@app.route("/api/charts/trend")
@login_required
def api_chart_trend():
    return jsonify(get_zone_trend_chart_data())


@app.route("/api/charts/zone_bar")
@login_required
def api_chart_zone_bar():
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT z.name,
               AVG(latest.fill_level) AS avg_fill,
               COUNT(b.id)            AS bin_count,
               SUM(CASE WHEN latest.fill_level > 80 THEN 1 ELSE 0 END) AS overflow
        FROM zones z
        JOIN bins b ON b.zone_id = z.id
        JOIN (
            SELECT bin_id, fill_level,
                   ROW_NUMBER() OVER (PARTITION BY bin_id ORDER BY recorded_at DESC) AS rn
            FROM bin_status
        ) latest ON latest.bin_id = b.id AND latest.rn = 1
        GROUP BY z.id ORDER BY z.id
    """)
    rows = c.fetchall()
    conn.close()
    labels   = [r["name"] for r in rows]
    avg_fill = [round(r["avg_fill"] or 0, 1) for r in rows]
    overflow = [r["overflow"] for r in rows]
    return jsonify({
        "labels":   labels,
        "avg_fill": avg_fill,
        "overflow": overflow,
    })


# ══════════════════════════════════════════════════════════════════════════════
#  API  –  Live data update trigger
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/simulate/tick", methods=["POST"])
@login_required
@role_required("admin", "supervisor")
def api_simulate_tick():
    simulate_once()
    return jsonify({"success": True, "message": "Simulation tick completed."})


# ══════════════════════════════════════════════════════════════════════════════
#  CSV Export
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/export/bins")
@login_required
def export_bins():
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT b.bin_code, z.name AS zone, b.bin_type, b.lat, b.lng,
               b.capacity_kg,
               ROUND(latest.fill_level, 1)  AS current_fill_pct,
               ROUND(latest.weight_kg,  1)  AS current_weight_kg,
               latest.recorded_at           AS last_reading
        FROM bins b
        JOIN zones z ON b.zone_id = z.id
        JOIN (
            SELECT bin_id, fill_level, weight_kg, recorded_at,
                   ROW_NUMBER() OVER (PARTITION BY bin_id ORDER BY recorded_at DESC) AS rn
            FROM bin_status
        ) latest ON latest.bin_id = b.id AND latest.rn = 1
        ORDER BY b.id
    """)
    rows = c.fetchall()
    conn.close()

    output  = io.StringIO()
    writer  = csv.DictWriter(output, fieldnames=rows[0].keys() if rows else [])
    writer.writeheader()
    writer.writerows([dict(r) for r in rows])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=bins_export.csv"}
    )


@app.route("/api/export/collection")
@login_required
def export_collection():
    conn = get_db()
    c    = conn.cursor()
    c.execute("""
        SELECT cl.id, b.bin_code, z.name AS zone, cl.vehicle_id,
               cl.driver_name, cl.collected_kg, cl.collected_at
        FROM collection_log cl
        JOIN bins b ON cl.bin_id = b.id
        JOIN zones z ON cl.zone_id = z.id
        ORDER BY cl.collected_at DESC
    """)
    rows = c.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys() if rows else [])
    writer.writeheader()
    writer.writerows([dict(r) for r in rows])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=collection_log.csv"}
    )


# ══════════════════════════════════════════════════════════════════════════════
#  Entry point
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 60)
    print("  Smart Waste Management System  –  Nagpur Municipal Corp")
    print("  Open: http://localhost:5000")
    print("  Login: admin / admin123")
    print("=" * 60)
    app.run(debug=True, host="0.0.0.0", port=5000, use_reloader=False)
