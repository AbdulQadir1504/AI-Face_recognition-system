"""Streamlit UI for AI Security System using FastAPI backend."""

import time
import requests
import streamlit as st

API_URL = "http://localhost:8000"

st.set_page_config(page_title="AI Security Dashboard", layout="wide")

st.title("AI Security System - FastAPI + Streamlit Frontend")

col1, col2 = st.columns([2, 1])

with col2:
    st.markdown("### Controls")
    load_frame = st.button("Refresh Frame")
    interval = st.slider("Refresh interval (seconds)", min_value=0.1, max_value=2.0, value=0.5, step=0.1)
    show_stream = st.checkbox("Live stream (MJPEG)")

with col1:
    frame_placeholder = st.empty()

status = st.empty()


def get_stats():
    try:
        r = requests.get(f"{API_URL}/stats", timeout=2)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def get_alert_summary():
    try:
        r = requests.get(f"{API_URL}/alerts", timeout=2)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


def get_frame_bytes():
    try:
        r = requests.get(f"{API_URL}/camera/frame", timeout=2)
        if r.status_code == 200:
            return r.content
    except Exception:
        return None


def display_snapshot():
    frame = get_frame_bytes()
    if frame is None:
        frame_placeholder.warning("Frame not available yet. Is FastAPI running?")
    else:
        frame_placeholder.image(frame, channels="BGR", use_column_width=True)


def run_live_loop():
    while True:
        display_snapshot()
        stats_data = get_stats()
        alert_data = get_alert_summary()

        st.sidebar.markdown("### System Stats")
        st.sidebar.write(stats_data)

        st.sidebar.markdown("### Alert Log Summary")
        st.sidebar.write(alert_data)

        time.sleep(interval)


if show_stream:
    st.success("Live stream enabled. Make sure FastAPI server is running on port 8000.")
    run_live_loop()
else:
    if load_frame:
        display_snapshot()
        status.info("Snapshot loaded")
    else:
        st.info("Toggle 'Live stream' or click 'Refresh Frame' to start.")

st.sidebar.markdown("---")
st.sidebar.markdown("### Backend endpoints")
st.sidebar.markdown(f"- Camera frame: {API_URL}/camera/frame")
st.sidebar.markdown(f"- MJPEG stream: {API_URL}/camera/stream")
st.sidebar.markdown(f"- Stats: {API_URL}/stats")
st.sidebar.markdown(f"- Alert summary: {API_URL}/alerts")
