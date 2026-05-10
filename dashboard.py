import sqlite3
import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import plotly.express as px
import os

# Set up page config
st.set_page_config(page_title="Real-Time Server Monitoring", page_icon="🖥️", layout="wide")

# Auto-refresh the dashboard every 5 seconds (5000 milliseconds)
# This replaces the need for time.sleep() and manual st.rerun()
count = st_autorefresh(interval=5000, limit=None, key="data_refresh")

st.title("🖥️ Real-Time Server Monitoring Dashboard")
st.markdown("Automatically updating every 5 seconds from SQLite database. Metrics are collected continuously.")

# Database connection
DB_FILE = "monitor.db"

@st.cache_data(ttl=2)
def load_data():
    if not os.path.isfile(DB_FILE):
        return pd.DataFrame()
        
    try:
        conn = sqlite3.connect(DB_FILE)
        # Fetch data and parse dates
        query = "SELECT timestamp, ip as Server, status as Status, latency as Latency, cpu as CPU, ram as RAM, disk as Disk FROM monitor_logs ORDER BY timestamp DESC LIMIT 2000"
        df = pd.read_sql(query, conn)
        conn.close()
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df
    except sqlite3.OperationalError:
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return pd.DataFrame()

@st.cache_data(ttl=2)
def load_outages():
    if not os.path.isfile(DB_FILE):
        return pd.DataFrame()
        
    try:
        conn = sqlite3.connect(DB_FILE)
        query = "SELECT ip as 'IP Address', down_start_time as 'Down Start Time', recovery_time as 'Recovery Time', duration FROM outages ORDER BY down_start_time DESC LIMIT 100"
        df = pd.read_sql(query, conn)
        conn.close()
        return df
    except sqlite3.OperationalError:
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error loading outages: {e}")
        return pd.DataFrame()

df = load_data()

if df.empty:
    st.warning("No data found or waiting for `monitor.py` to start logging to `monitor.db`...")
    st.stop()

# Get the latest entry for each server
latest_df = df.drop_duplicates(subset=["Server"], keep="first")

# Calculate global metrics
total_servers = len(latest_df)
active_servers = len(latest_df[latest_df["Status"].isin(["UP", "ICMP_BLOCKED"])])
down_servers = len(latest_df[latest_df["Status"] == "DOWN"])

avg_cpu = latest_df[latest_df["Status"] != "DOWN"]["CPU"].mean() if "CPU" in latest_df.columns else 0
avg_ram = latest_df[latest_df["Status"] != "DOWN"]["RAM"].mean() if "RAM" in latest_df.columns else 0
avg_disk = latest_df[latest_df["Status"] != "DOWN"]["Disk"].mean() if "Disk" in latest_df.columns else 0

if pd.isna(avg_cpu): avg_cpu = 0
if pd.isna(avg_ram): avg_ram = 0
if pd.isna(avg_disk): avg_disk = 0

# Display metrics
st.subheader("Global Metrics")
col1, col2 = st.columns(2)
col1.metric("Total Servers", total_servers)

status_delta = f"All Good" if down_servers == 0 else f"-{down_servers} Down"
delta_color = "normal" if down_servers == 0 else "inverse"
col2.metric("Active Servers", active_servers, status_delta, delta_color=delta_color)

st.markdown("---")

# Sidebar Filters
st.sidebar.header("Filters")
selected_servers = st.sidebar.multiselect("Filter by Server/Device", options=df["Server"].unique(), default=[])
selected_statuses = st.sidebar.multiselect("Filter by Status", options=df["Status"].unique(), default=[])

# Apply filters
filtered_df = df.copy()
if selected_servers:
    filtered_df = filtered_df[filtered_df["Server"].isin(selected_servers)]
if selected_statuses:
    filtered_df = filtered_df[filtered_df["Status"].isin(selected_statuses)]

# Main Dashboard layout
col_left, col_right = st.columns([1, 1])

with col_left:
    st.subheader("🛑 Downtime & Recovery Analytics")
    outages_df = load_outages()
    
    if not outages_df.empty:
        # Format dates for table display
        display_outages = outages_df.copy()
        
        def format_duration(seconds):
            if pd.isna(seconds):
                return "Ongoing"
            secs = int(seconds)
            mins = secs // 60
            rem_secs = secs % 60
            if mins > 0:
                return f"{mins}m {rem_secs}s"
            return f"{rem_secs}s"
            
        display_outages["Downtime Duration"] = display_outages["duration"].apply(format_duration)
        display_outages = display_outages.drop(columns=["duration"])
        
        # Only show the time component as requested in example: "10:32:10"
        display_outages["Down Start Time"] = pd.to_datetime(display_outages["Down Start Time"]).dt.strftime('%H:%M:%S')
        display_outages["Recovery Time"] = pd.to_datetime(display_outages["Recovery Time"]).dt.strftime('%H:%M:%S').fillna("Ongoing")
        
        # Table
        st.markdown("**Downtime Analytics Table**")
        st.dataframe(display_outages, width='stretch', hide_index=True)
        
        # Graph
        st.markdown("**Recovery Duration Visualization**")
        graph_df = outages_df.dropna(subset=["duration"]).copy()
        
        if not graph_df.empty:
            # Sort by duration to show longest clearly
            graph_df = graph_df.sort_values("duration", ascending=True)
            
            fig_outages = px.bar(
                graph_df,
                y="IP Address",
                x="duration",
                orientation='h',
                title="Downtime Duration per Server (Seconds)",
                color="duration",
                color_continuous_scale="Reds",
                labels={"duration": "Duration (s)", "IP Address": "Server"}
            )
            fig_outages.update_layout(margin=dict(l=0, r=0, t=30, b=0), height=350)
            st.plotly_chart(fig_outages, use_container_width=True)
        else:
            st.info("No completed outages to graph yet.")
    else:
        st.info("No outages recorded yet.")

with col_right:
    st.subheader("📡 Live Server Status")
    
    def highlight_status(row):
        if row['Status'] == 'DOWN':
            return ['background-color: #ffcccc; color: black'] * len(row)
        elif row['Status'] == 'ICMP_BLOCKED':
            return ['background-color: #ffe5b4; color: black'] * len(row)
        elif row['Status'] == 'UP':
            return ['background-color: #ccffcc; color: black'] * len(row)
        return [''] * len(row)
    
    # We display the filtered log table with newest entries at the top
    display_df = filtered_df.drop(columns=['timestamp']).head(15)
    display_df.insert(0, "Time", filtered_df['timestamp'].dt.strftime('%H:%M:%S'))
    
    st.dataframe(display_df.style.apply(highlight_status, axis=1), width='stretch', hide_index=True)

    st.subheader("⏱️ Current Latency")
    if not latest_df.empty:
        fig_lat = px.bar(latest_df, x="Server", y="Latency", color="Status", 
                         color_discrete_map={"UP": "green", "DOWN": "red", "ICMP_BLOCKED": "orange"},
                         title="Latest Latency per Server (ms)")
        fig_lat.update_layout(margin=dict(l=0, r=0, t=30, b=0), height=300)
        st.plotly_chart(fig_lat, use_container_width=True)
