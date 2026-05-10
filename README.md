# BSP Server Monitoring System

A real-time Server Monitoring and Downtime Analytics System developed using Python during internship work at BSP (Bhilai Steel Plant).

The system continuously monitors multiple servers using ICMP ping and TCP fallback checks, logs server activity, tracks downtime and recovery durations, stores monitoring history in SQLite, and visualizes live analytics using Streamlit.

---

# Features

## Real-Time Monitoring
- Continuous server monitoring
- Multi-server support
- ICMP ping monitoring
- TCP fallback checks
- Automatic status updates

## Downtime Analytics
- Down start time tracking
- Recovery time tracking
- Downtime duration calculation
- Failure analytics
- Recovery history

## Dashboard
- Streamlit-based live dashboard
- Active/Down server metrics
- Live status table
- Downtime analytics visualization
- Recovery duration charts
- Auto-refresh support

## Logging & Storage
- CSV logging
- SQLite database integration
- Historical monitoring records
- Excel report generation
- Failure summary charts

---

# Technologies Used

- Python
- Streamlit
- SQLite
- pandas
- openpyxl
- socket
- subprocess

---

# Project Structure

```text
bsp-server-monitoring-system/
│
├── monitor.py          # Main monitoring backend
├── dashboard.py        # Streamlit dashboard
├── server1.txt         # List of server IPs
├── monitor.csv         # Live monitoring CSV
├── monitor.db          # SQLite database
├── requirements.txt
├── README.md
