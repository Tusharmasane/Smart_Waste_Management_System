<div align="center">

<img src="assets/banner.svg" alt="Smart Waste Management System" width="100%"/>

<a href="https://github.com/Tusharmasane/smart-waste">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&duration=3000&pause=900&color=10B981&center=true&vCenter=true&width=700&lines=Real-time+smart+bin+monitoring+%F0%9F%97%91%EF%B8%8F;Overflow+alerts+in+seconds+%F0%9F%9A%A8;7-day+fill+forecasts+with+Random+Forest+%F0%9F%A4%96;Built+for+Nagpur+Municipal+Corporation+%F0%9F%8F%99%EF%B8%8F" alt="Typing animation"/>
</a>

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?style=for-the-badge&logo=chartdotjs&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?style=for-the-badge&logo=leaflet&logoColor=white)

![Status](https://img.shields.io/badge/status-active-10b981?style=flat-square)
![License](https://img.shields.io/badge/license-educational-blue?style=flat-square)
![Made with love](https://img.shields.io/badge/made%20with-%E2%9D%A4-red?style=flat-square)

**[✨ Features](#-features) · [🏗️ Architecture](#%EF%B8%8F-architecture) · [🤖 ML](#-ml-forecasting) · [🚀 Quick Start](#-quick-start) · [🔌 API](#-api-reference)**

</div>

---

## 📖 About

**Smart Waste Management System** is a web dashboard that helps a city monitor its waste bins in real time. Sensors (simulated here) report how full each bin is, the system raises **alerts** before bins overflow, tracks **collection trips**, shows every bin on a **live map**, and uses **machine learning** to predict how full each zone will be over the next 7 days.

It is modelled on **5 zones of Nagpur** with **50 smart bins**, 30 days of historical data, and a background simulator that keeps the data alive.

<div align="center">

| 🗑️ **50** smart bins | 📍 **5** city zones | ⏱️ **30 s** sensor refresh | 🔮 **7-day** forecast |
|:---:|:---:|:---:|:---:|

</div>

---

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### 📊 Live Dashboard
Instant KPIs: total bins, overflow & critical bins, average fill level, efficiency, open alerts and today's collections.

### 🗺️ Interactive Map
Every bin plotted on a Leaflet map, colour-coded by fill level:
🟢 under 50% &nbsp; 🟠 50–80% &nbsp; 🔴 over 80%

### 📍 Zone Analysis
Compare all 5 zones by average fill, peak fill, overflow count and efficiency.

</td>
<td width="50%" valign="top">

### 🚨 Smart Alerts
`HIGH_FILL` and `OVERFLOW` alerts are raised automatically and **auto-resolve** once the bin is emptied. Staff can also resolve them manually.

### 🚛 Collection Log
Paginated history of which vehicle and driver collected how many kg from which bin.

### 🤖 ML Forecasting
Random Forest predicts the next 7 days of fill levels per zone, shown on a trend chart.

</td>
</tr>
<tr>
<td valign="top">

### 🔐 Role-Based Access
Three roles: **admin**, **supervisor**, **viewer**. Only admin/supervisor can resolve alerts or trigger a simulation tick.

</td>
<td valign="top">

### ⬇️ CSV Export + 📡 IoT Simulator
Download bin status and collection history as CSV. A background thread generates fresh sensor readings every 30 seconds.

</td>
</tr>
</table>

---

## 🖼️ Preview

<div align="center">

<img src="assets/login-page.png" alt="Login page" width="85%"/>

<sub>Login portal with demo accounts · dark, responsive UI</sub>

</div>

> 💡 **Add your own screenshots:** run the app, take screenshots of the Dashboard, Live Map and Reports pages, save them in `assets/` and add them here with
> `<img src="assets/dashboard.png" width="85%"/>`

---

## 🏗️ Architecture

<div align="center">
  <img src="assets/architecture.svg" alt="System architecture" width="100%"/>
</div>

### 🔄 How a bin reading becomes an alert

```mermaid
sequenceDiagram
    autonumber
    participant S as 📡 Simulator
    participant D as 🗄️ SQLite
    participant F as ⚙️ Flask API
    participant U as 🖥️ Dashboard
    loop every 30 seconds
        S->>D: insert new fill / weight / temp reading
        S->>D: fill > 80% and no open alert? create alert
        S->>D: fill < 50%? auto-resolve alert
    end
    U->>F: GET /api/dashboard/kpis
    F->>D: latest reading per bin
    D-->>F: rows
    F-->>U: JSON → KPI cards, charts, map
```

---

## 🤖 ML Forecasting

<div align="center">
  <img src="assets/ml-pipeline.svg" alt="ML pipeline" width="100%"/>
</div>

| Step | What happens |
|------|--------------|
| **1. Aggregate** | Daily average fill level per zone from `bin_status` |
| **2. Features** | Day of week / month, week of year, month, lags (1, 2, 7 days), rolling means (3 and 7 days) |
| **3. Scale** | `StandardScaler` |
| **4. Train** | `RandomForestRegressor` (120 trees, max depth 6, `random_state=42`) |
| **5. Forecast** | Predicts day by day, feeding each prediction back in as the next lag; clamped to 5–95% |

If there is too little data, a simple linear fallback is used.

---

## 🛠️ Tech Stack

| Layer | Technology |
|:------|:-----------|
| 🐍 Backend | Python, Flask 3, Flask-Cors |
| 🗄️ Database | SQLite (WAL mode) |
| 🧠 Machine Learning | scikit-learn, pandas, NumPy |
| 🎨 Frontend | HTML, CSS, JavaScript, Chart.js 4.4, Leaflet 1.9 |

---

## 📁 Project Structure

```text
smart-waste/
├── 📄 app.py             # Flask app: routes, auth, REST APIs, CSV export
├── 🗄️ database.py        # SQLite schema + seed data
├── 🤖 ml_model.py        # Feature engineering + Random Forest forecast
├── 📡 simulator.py       # Background IoT sensor simulator
├── 📦 requirements.txt   # Python dependencies
├── 🎨 templates/         # login, dashboard, map, zones, alerts, collection, reports, features
├── ✨ static/            # style.css, main.js
└── 🖼️ assets/            # README images
```

<details>
<summary><b>🗄️ Database schema (click to expand)</b></summary>
<br/>

| Table | Purpose |
|-------|---------|
| `zones` | 5 Nagpur zones with coordinates, area and population |
| `bins` | 50 bins with location, capacity and type (General / Recyclable / Organic / Hazardous) |
| `bin_status` | Time-series sensor readings: fill level, weight, temperature |
| `alerts` | Overflow / high-fill / sensor-error alerts with severity and resolved state |
| `collection_log` | Collection records: vehicle, driver, kg, time |
| `users` | Accounts with role and SHA-256 hashed password |

On first run the database is created and seeded with 30 days of readings (4 per bin per day), alerts and collection history.

</details>

---

## 🚀 Quick Start

```bash
# 1️⃣ Clone
git clone https://github.com/Tusharmasane/Smart_Waste_Management_System.git
cd Smart_Waste_Management_System

# 2️⃣ (Optional) virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3️⃣ Install dependencies
pip install -r requirements.txt

# 4️⃣ Run
python app.py
```

Then open **http://localhost:5000** 🎉 (the database is created automatically on first run).

> **Requires Python 3.10+** (the code uses `int | None` type hints). The map and charts load Chart.js and Leaflet from a CDN, so you need an internet connection.

### 🔑 Demo Accounts

| Role | Username | Password |
|:----:|:--------:|:--------:|
| 👑 Admin | `admin` | `admin123` |
| 🧑‍💼 Supervisor | `supervisor` | `sup123` |
| 👀 Viewer | `viewer` | `view123` |

> ⚠️ Demo credentials for local use only. Change them before any real deployment.

---

## 🔌 API Reference

<details>
<summary><b>All endpoints (login required) – click to expand</b></summary>
<br/>

| Method | Endpoint | Description |
|:------:|----------|-------------|
| `GET` | `/api/dashboard/kpis` | Dashboard summary numbers |
| `GET` | `/api/map/bins` | All bins with latest fill and colour |
| `GET` | `/api/zones/summary` | Per-zone statistics |
| `GET` | `/api/alerts?resolved=0\|1` | Open or resolved alerts |
| `POST` | `/api/alerts/resolve/<id>` | Resolve an alert 🔒 *admin / supervisor* |
| `GET` | `/api/collection?page=&per_page=` | Paginated collection log |
| `GET` | `/api/ml/forecast?zone_id=` | 7-day forecast (one zone or city-wide) |
| `GET` | `/api/ml/all_zones_forecast` | 7-day forecast for all zones |
| `GET` | `/api/charts/trend` | 30-day trend chart data |
| `GET` | `/api/charts/zone_bar` | Zone comparison chart data |
| `POST` | `/api/simulate/tick` | Trigger one simulation tick 🔒 *admin / supervisor* |
| `GET` | `/api/export/bins` | Download bins CSV |
| `GET` | `/api/export/collection` | Download collection log CSV |

</details>

---

## 🔮 Roadmap

- [x] Live dashboard, map, alerts and collection log
- [x] Random Forest 7-day forecasting
- [x] Role-based access and CSV export
- [ ] Connect real IoT sensors (MQTT / HTTP)
- [ ] Collection route optimisation
- [ ] Salted password hashing and secrets via environment variables
- [ ] Model evaluation metrics (MAE / RMSE) and per-bin forecasts
- [ ] Docker support and cloud deployment

---

## 👤 Author

<div align="center">

**Tushar Masane**

[![GitHub](https://img.shields.io/badge/GitHub-Tusharmasane-181717?style=for-the-badge&logo=github)](https://github.com/Tusharmasane)

⭐ If you found this project useful, please give it a star!


<sub>Made with ♻️ for cleaner cities · Educational project</sub>

</div>
