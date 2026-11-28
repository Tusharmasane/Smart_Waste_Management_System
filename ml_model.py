"""
ml_model.py
Predicts next-7-day fill levels per zone using scikit-learn RandomForest.
Also returns 30-day trend data with ML forecast overlay for charts.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from database import get_db


# ── Helpers ────────────────────────────────────────────────────────────────────

def _load_daily_fill(zone_id: int | None = None) -> pd.DataFrame:
    """Return daily average fill level, optionally filtered by zone."""
    conn = get_db()
    query = """
        SELECT
            DATE(bs.recorded_at) AS day,
            b.zone_id,
            AVG(bs.fill_level)   AS avg_fill,
            MAX(bs.fill_level)   AS max_fill,
            COUNT(*)             AS readings
        FROM bin_status bs
        JOIN bins b ON bs.bin_id = b.id
        {where}
        GROUP BY DATE(bs.recorded_at), b.zone_id
        ORDER BY day
    """
    where = f"WHERE b.zone_id = {zone_id}" if zone_id else ""
    df = pd.read_sql_query(query.format(where=where), conn)
    conn.close()
    df["day"] = pd.to_datetime(df["day"])
    return df


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Engineer time-based features from daily data."""
    df = df.copy().sort_values("day").reset_index(drop=True)
    df["day_of_week"]  = df["day"].dt.dayofweek
    df["day_of_month"] = df["day"].dt.day
    df["week_of_year"] = df["day"].dt.isocalendar().week.astype(int)
    df["month"]        = df["day"].dt.month
    df["lag_1"]        = df["avg_fill"].shift(1)
    df["lag_2"]        = df["avg_fill"].shift(2)
    df["lag_7"]        = df["avg_fill"].shift(7)
    df["rolling_3"]    = df["avg_fill"].rolling(3, min_periods=1).mean()
    df["rolling_7"]    = df["avg_fill"].rolling(7, min_periods=1).mean()
    df = df.dropna()
    return df


FEATURE_COLS = [
    "day_of_week", "day_of_month", "week_of_year", "month",
    "lag_1", "lag_2", "lag_7", "rolling_3", "rolling_7",
]


# ── Core Prediction ────────────────────────────────────────────────────────────

def train_and_predict(zone_id: int | None = None) -> dict:
    """
    Train a RandomForest on historical fill data and forecast next 7 days.
    Returns dict with 'historical' and 'forecast' lists.
    """
    df_raw = _load_daily_fill(zone_id)

    if df_raw.empty or len(df_raw) < 10:
        return _fallback_prediction()

    # Aggregate across zones if no specific zone selected
    if zone_id is None:
        df_agg = df_raw.groupby("day", as_index=False).agg(
            avg_fill=("avg_fill", "mean"),
            max_fill=("max_fill", "max"),
        )
    else:
        df_agg = df_raw[["day", "avg_fill", "max_fill"]].copy()

    df_feat = _build_features(df_agg)
    if len(df_feat) < 8:
        return _fallback_prediction()

    X = df_feat[FEATURE_COLS].values
    y = df_feat["avg_fill"].values

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = RandomForestRegressor(
        n_estimators=120,
        max_depth=6,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_scaled, y)

    # Historical series (last 30 days)
    historical = [
        {
            "date":  row["day"].strftime("%Y-%m-%d"),
            "value": round(float(row["avg_fill"]), 1),
        }
        for _, row in df_agg.tail(30).iterrows()
    ]

    # Forecast next 7 days using iterative prediction
    last_row = df_feat.iloc[-1].copy()
    forecast = []
    rolling_window = list(df_agg["avg_fill"].tail(7))

    for i in range(1, 8):
        next_day = df_agg["day"].iloc[-1] + timedelta(days=i)
        feat_vec = np.array([[
            next_day.dayofweek,
            next_day.day,
            int(next_day.isocalendar()[1]),
            next_day.month,
            rolling_window[-1],
            rolling_window[-2] if len(rolling_window) >= 2 else rolling_window[-1],
            rolling_window[-7] if len(rolling_window) >= 7 else rolling_window[0],
            np.mean(rolling_window[-3:]),
            np.mean(rolling_window[-7:]),
        ]])
        feat_scaled = scaler.transform(feat_vec)
        pred = float(model.predict(feat_scaled)[0])
        pred = round(max(5.0, min(95.0, pred)), 1)
        forecast.append({"date": next_day.strftime("%Y-%m-%d"), "value": pred})
        rolling_window.append(pred)

    return {
        "historical": historical,
        "forecast":   forecast,
        "model_info": {
            "algorithm":  "RandomForest",
            "n_estimators": 120,
            "trained_on": len(df_feat),
            "zone_id":    zone_id,
        },
    }


def predict_all_zones() -> dict:
    """Return 7-day forecast for all 5 zones."""
    conn = get_db()
    c    = conn.cursor()
    c.execute("SELECT id, name FROM zones")
    zones = c.fetchall()
    conn.close()

    result = {}
    for zone in zones:
        zid  = zone["id"]
        name = zone["name"]
        pred = train_and_predict(zone_id=zid)
        result[name] = {
            "zone_id":  zid,
            "forecast": pred["forecast"],
        }
    return result


def get_zone_trend_chart_data() -> dict:
    """
    Returns data for the 30-day trend chart:
    { labels: [...dates], datasets: [{label: 'North Nagpur', data: [...]}, ...] }
    """
    conn = get_db()
    df = pd.read_sql_query("""
        SELECT DATE(bs.recorded_at) AS day, z.name AS zone_name,
               AVG(bs.fill_level) AS avg_fill
        FROM bin_status bs
        JOIN bins b ON bs.bin_id = b.id
        JOIN zones z ON b.zone_id = z.id
        GROUP BY DATE(bs.recorded_at), z.name
        ORDER BY day
    """, conn)
    conn.close()

    df["day"] = pd.to_datetime(df["day"])
    last_30 = df[df["day"] >= df["day"].max() - timedelta(days=29)]

    all_dates = sorted(last_30["day"].dt.strftime("%Y-%m-%d").unique().tolist())
    zones     = last_30["zone_name"].unique().tolist()

    zone_colors = {
        "North Nagpur":   "#06b6d4",
        "South Nagpur":   "#10b981",
        "East Nagpur":    "#f59e0b",
        "West Nagpur":    "#8b5cf6",
        "Central Nagpur": "#ef4444",
    }

    datasets = []
    for zone in zones:
        zdf  = last_30[last_30["zone_name"] == zone].set_index("day")
        data = []
        for d in all_dates:
            dt = pd.to_datetime(d)
            if dt in zdf.index:
                data.append(round(float(zdf.loc[dt, "avg_fill"]), 1))
            else:
                data.append(None)
        datasets.append({
            "label":           zone,
            "data":            data,
            "borderColor":     zone_colors.get(zone, "#94a3b8"),
            "backgroundColor": zone_colors.get(zone, "#94a3b8") + "22",
            "tension":         0.4,
            "fill":            False,
        })

    return {"labels": all_dates, "datasets": datasets}


# ── Fallback ───────────────────────────────────────────────────────────────────

def _fallback_prediction() -> dict:
    """Return simple linear fallback when not enough data."""
    today = datetime.today()
    historical = [
        {
            "date":  (today - timedelta(days=30 - i)).strftime("%Y-%m-%d"),
            "value": round(30 + i * 1.2 + (i % 3) * 2, 1),
        }
        for i in range(30)
    ]
    last_val = historical[-1]["value"]
    forecast = [
        {
            "date":  (today + timedelta(days=i)).strftime("%Y-%m-%d"),
            "value": round(min(95, last_val + i * 1.5), 1),
        }
        for i in range(1, 8)
    ]
    return {"historical": historical, "forecast": forecast, "model_info": {"algorithm": "Fallback-Linear"}}
