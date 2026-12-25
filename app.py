import streamlit as st
import pandas as pd
import numpy as np
import math
import time
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AJet ESB Check-in Simulation", layout="wide")

st.markdown("""
    <style>
    .stApp {
        background-color: #F4F7FB;
        color: #1E293B;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 15px 18px;
        border-radius: 10px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
    }
    div[data-testid="stMetricLabel"] p {
        color: #475569 !important;
        font-size: 0.9rem !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetricValue"] div {
        color: #0F172A !important;
        font-size: 1.5rem !important;
        font-weight: 700 !important;
    }
    div[data-testid="stContainer"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 18px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
    }
    h1, h2, h3 {
        color: #0F172A !important;
    }
    p, label {
        color: #334155 !important;
    }
    .stButton > button {
        background-color: #1D4ED8;
        color: #FFFFFF !important;
        border-radius: 8px;
        border: none;
        padding: 0.55rem 1.2rem;
        font-weight: 600;
        width: 100%;
    }
    .stButton > button:hover {
        background-color: #1E40AF;
        color: #FFFFFF !important;
    }
    </style>
""", unsafe_allow_html=True)

HOURLY_DATA = {
    "Monday (Dec 21)":    [0, 0, 0, 0, 57, 399, 76, 152, 152, 171, 190, 190, 133, 19, 76, 114, 266, 133, 0, 0, 38, 228, 38],
    "Tuesday (Dec 22)":   [0, 0, 0, 0, 95, 570, 95, 57, 19, 133, 209, 95, 19, 19, 76, 114, 266, 133, 0, 0, 0, 0, 0],
    "Wednesday (Dec 23)": [0, 0, 0, 0, 76, 513, 95, 133, 95, 190, 228, 38, 0, 19, 76, 114, 285, 247, 19, 0, 0, 0, 0],
    "Thursday (Dec 24)":  [0, 0, 0, 0, 57, 399, 133, 152, 152, 38, 114, 95, 133, 38, 133, 209, 361, 190, 0, 0, 19, 171, 38],
    "Friday (Dec 25)":    [0, 0, 0, 0, 95, 570, 152, 152, 95, 114, 171, 171, 76, 19, 133, 133, 323, 209, 19, 0, 38, 228, 38],
    "Saturday (Dec 26)":  [0, 0, 0, 0, 76, 513, 95, 19, 57, 114, 95, 114, 190, 38, 76, 114, 266, 133, 0, 0, 0, 114, 38],
    "Sunday (Dec 27)":    [0, 0, 0, 0, 76, 456, 133, 133, 38, 133, 114, 76, 57, 19, 133, 133, 323, 228, 76, 0, 38, 228, 38],
}

DEFAULT_SHIFTS = {
    "Monday (Dec 21)":    (3, 13, 7, 9),
    "Tuesday (Dec 22)":   (0, 19, 8, 9),
    "Wednesday (Dec 23)": (0, 17, 8, 10),
    "Thursday (Dec 24)":  (0, 13, 6, 12),
    "Friday (Dec 25)":    (0, 19, 7, 11),
    "Saturday (Dec 26)":  (0, 17, 7, 9),
    "Sunday (Dec 27)":    (0, 15, 5, 11),
}

def erlang_c_metrics(lam, mu, c):
    if lam <= 0:
        return 0.0, 0.0, 0.0, 0.0
    if c <= 0:
        return float('inf'), 1.0, float('inf'), float('inf')
    a = lam / mu
    rho = a / c
    if rho >= 1:
        return rho, 1.0, float('inf'), float('inf')
    sum_terms = sum((a**n) / math.factorial(n) for n in range(c))
    last_term = (a**c) / (math.factorial(c) * (1 - rho))
    p0 = 1.0 / (sum_terms + last_term)
    pw = last_term * p0
    lq = pw * (rho / (1 - rho))
    wq_min = (lq / lam) * 60.0
    return rho, pw, lq, wq_min

st.title("AJet Ankara Esenboğa (ESB) Check-in Capacity & Queueing Simulation")
st.markdown("December 21–27, 2026 Winter Schedule  |  **212 Domestic Flights**  |  17 Destinations  |  Fleet Avg.: **197.69 seats** (118 aircraft)")

with st.container():
    st.subheader("Model Parameters & Shift Configuration")
    p0_col, p1, p2, p3, p4 = st.columns([1.3, 1.1, 1.1, 1.1, 1.2])
    with p0_col:
        selected_day = st.selectbox("Select Day", list(HOURLY_DATA.keys()), index=4)
    with p1:
        avg_seats = st.number_input("Avg. Aircraft Capacity (Seats)", value=197.69, step=1.0)
    with p2:
        load_factor = st.slider("Passenger Load Factor (%)", 50.0, 100.0, 85.9, 0.1) / 100.0
    with p3:
        counter_ratio = st.slider("Counter Utilization Rate (%)", 10.0, 100.0, 45.0, 1.0) / 100.0
    with p4:
        service_time = st.slider("Avg. Processing Time (min)", 1.0, 3.5, 1.8, 0.1)

    d_night, d_morning, d_day, d_evening = DEFAULT_SHIFTS[selected_day]
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        c_night = st.number_input("Night (00:00–05:30 | 5.5 h)", min_value=0, max_value=30, value=d_night, key=f"n_{selected_day}")
    with s2:
        c_morning = st.number_input("Morning (05:30–08:30 | 3.0 h)", min_value=1, max_value=30, value=d_morning, key=f"m_{selected_day}")
    with s3:
        c_day = st.number_input("Daytime (08:30–17:00 | 8.5 h)", min_value=1, max_value=30, value=d_day, key=f"d_{selected_day}")
    with s4:
        c_evening = st.number_input("Evening (17:00–24:00 | 7.0 h)", min_value=1, max_value=30, value=d_evening, key=f"e_{selected_day}")

mu = 60.0 / service_time
base_passengers = round(197.69 * 0.859 * 0.45)
passengers_per_flight = round(avg_seats * load_factor * counter_ratio)
scale_factor = passengers_per_flight / base_passengers if base_passengers > 0 else 1.0

hours = list(range(1, 24))
hourly_lambda = np.array([round(val * scale_factor) for val in HOURLY_DATA[selected_day]])

rows = []
for h, lam in zip(hours, hourly_lambda):
    if 0 <= h <= 5:
        shift, c = "Night", c_night
    elif 6 <= h <= 8:
        shift, c = "Morning", c_morning
    elif 9 <= h <= 16:
        shift, c = "Daytime", c_day
    else:
        shift, c = "Evening", c_evening
    rho, pw, lq, wq = erlang_c_metrics(lam, mu, c)
    rows.append({
        "Hour": f"{h:02d}:00",
        "Shift": shift,
        "Arrivals (λ)": int(lam),
        "Open Counters (c)": c,
        "Utilization (ρ %)": round(rho * 100, 1) if rho != float('inf') else 100.0,
        "Wait Prob. (Pw %)": round(pw * 100, 1),
        "Avg. Queue (Lq, passengers)": round(lq, 2) if lq != float('inf') else None,
        "Avg. Wait Time (Wq, min)": round(wq, 2) if wq != float('inf') else None
    })

df_res = pd.DataFrame(rows)

total_cs = (5.5 * c_night) + (3.0 * c_morning) + (8.5 * c_day) + (7.0 * c_evening)
baseline_cs = 24.0 * 19
savings_pct = ((baseline_cs - total_cs) / baseline_cs) * 100
valid_wq = df_res["Avg. Wait Time (Wq, min)"].dropna()
max_wq = valid_wq.max() if len(valid_wq) > 0 else 0.0

st.write("")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Counter Passengers / Flight", f"{passengers_per_flight} passengers")
k2.metric("Service Rate (μ)", f"{mu:.2f} passengers/hr")
k3.metric("Daily Counter-Hour Savings", f"{savings_pct:.1f}%", f"{total_cs:.1f} / {baseline_cs:.0f} counter-hours")
k4.metric("Max Avg. Waiting Time (Wq)", f"{max_wq:.2f} min")

st.write("")
def build_demand_chart(data_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=data_df["Hour"],
            y=data_df["Arrivals (λ)"],
            name="Passenger Arrivals (λ)",
            marker_color="#2563EB"
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=data_df["Hour"],
            y=data_df["Utilization (ρ %)"],
            name="System Utilization (ρ %)",
            mode="lines+markers",
            line=dict(color="#D97706", width=3),
            marker=dict(size=7)
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title=f"Hourly Passenger Demand vs. System Utilization — {selected_day}",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=420,
        margin=dict(l=40, r=40, t=55, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(range=[-0.5, 22.5], fixedrange=True),
        font=dict(color="#1E293B")
    )
    fig.update_yaxes(title_text="Passengers / Hour (λ)", secondary_y=False, range=[0, max(hourly_lambda.max() * 1.15, 100)])
    fig.update_yaxes(title_text="Utilization (%)", secondary_y=True, range=[0, 110])
    return fig

def build_wq_chart(data_df):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=data_df["Hour"],
        y=data_df["Avg. Wait Time (Wq, min)"].fillna(0),
        mode="lines+markers",
        fill="tozeroy",
        name="Avg. Waiting Time (min)",
        line=dict(color="#059669", width=3),
        fillcolor="rgba(5, 150, 105, 0.15)"
    ))
    fig.update_layout(
        title=f"Average Waiting Time (Wq) Profile — {selected_day}",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=420,
        margin=dict(l=40, r=40, t=55, b=40),
        xaxis=dict(range=[-0.5, 22.5], fixedrange=True),
        yaxis=dict(title="Minutes", range=[0, max(max_wq * 1.3, 1.5)]),
        font=dict(color="#1E293B")
    )
    return fig

b1, b2 = st.columns([1, 4])
with b1:
    run_anim = st.button("Run Live Simulation")

g1, g2 = st.columns(2)
chart_slot_1 = g1.empty()
chart_slot_2 = g2.empty()

if run_anim:
    for i in range(1, len(df_res) + 1):
        sub_df = df_res.iloc[:i]
        chart_slot_1.plotly_chart(build_demand_chart(sub_df), use_container_width=True)
        chart_slot_2.plotly_chart(build_wq_chart(sub_df), use_container_width=True)
        time.sleep(0.12)
else:
    chart_slot_1.plotly_chart(build_demand_chart(df_res), use_container_width=True)
    chart_slot_2.plotly_chart(build_wq_chart(df_res), use_container_width=True)

st.subheader("Hourly Erlang C (M/M/c) Performance Table")
st.dataframe(df_res, use_container_width=True, hide_index=True)

