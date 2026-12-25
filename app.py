import streamlit as st
import pandas as pd
import numpy as np
import math
import time
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AJet ESB Weekly Check-in Simulation", layout="wide")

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
    "Monday":    [0, 0, 0, 0, 57, 399, 76, 152, 152, 171, 190, 190, 133, 19, 76, 114, 266, 133, 0, 0, 38, 228, 38],
    "Tuesday":   [0, 0, 0, 0, 95, 570, 95, 57, 19, 133, 209, 95, 19, 19, 76, 114, 266, 133, 0, 0, 0, 0, 0],
    "Wednesday": [0, 0, 0, 0, 76, 513, 95, 133, 95, 190, 228, 38, 0, 19, 76, 114, 285, 247, 19, 0, 0, 0, 0],
    "Thursday":  [0, 0, 0, 0, 57, 399, 133, 152, 152, 38, 114, 95, 133, 38, 133, 209, 361, 190, 0, 0, 19, 171, 38],
    "Friday":    [0, 0, 0, 0, 95, 570, 152, 152, 95, 114, 171, 171, 76, 19, 133, 133, 323, 209, 19, 0, 38, 228, 38],
    "Saturday":  [0, 0, 0, 0, 76, 513, 95, 19, 57, 114, 95, 114, 190, 38, 76, 114, 266, 133, 0, 0, 0, 114, 38],
    "Sunday":    [0, 0, 0, 0, 76, 456, 133, 133, 38, 133, 114, 76, 57, 19, 133, 133, 323, 228, 76, 0, 38, 228, 38],
}

DEFAULT_SHIFTS = {
    "Monday":    (3, 13, 7, 9),
    "Tuesday":   (0, 19, 8, 9),
    "Wednesday": (0, 17, 8, 10),
    "Thursday":  (0, 13, 6, 12),
    "Friday":    (0, 19, 7, 11),
    "Saturday":  (0, 17, 7, 9),
    "Sunday":    (0, 15, 5, 11),
}

DAY_COLORS = {
    "Monday": "#2563EB",
    "Tuesday": "#DC2626",
    "Wednesday": "#059669",
    "Thursday": "#D97706",
    "Friday": "#7C3AED",
    "Saturday": "#0891B2",
    "Sunday": "#4F46E5",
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

st.title("AJet Ankara Esenboğa (ESB) Weekly Check-in Capacity & Queueing Simulation")
st.markdown("December 21–27, 2026 Winter Schedule  |  **212 Domestic Flights**  |  17 Destinations  |  Fleet Avg.: **197.69 seats** (118 aircraft)")

with st.container():
    st.subheader("Global Model Parameters (Applied Across All 7 Days)")
    p1, p2, p3, p4 = st.columns(4)
    with p1:
        avg_seats = st.number_input("Avg. Aircraft Capacity (Seats)", value=197.69, step=1.0)
    with p2:
        load_factor = st.slider("Passenger Load Factor (%)", 50.0, 100.0, 85.9, 0.1) / 100.0
    with p3:
        counter_ratio = st.slider("Counter Utilization Rate (%)", 10.0, 100.0, 45.0, 1.0) / 100.0
    with p4:
        service_time = st.slider("Avg. Processing Time (min)", 1.0, 3.5, 1.8, 0.1)

mu = 60.0 / service_time
base_passengers = round(197.69 * 0.859 * 0.45)
passengers_per_flight = round(avg_seats * load_factor * counter_ratio)
scale_factor = passengers_per_flight / base_passengers if base_passengers > 0 else 1.0

hours = list(range(1, 24))
hour_labels = [f"{h:02d}:00" for h in hours]
days = list(HOURLY_DATA.keys())

weekly_summary = []
hourly_profiles = {}
shift_matrix = []

for day in days:
    lam_list = [round(v * scale_factor) for v in HOURLY_DATA[day]]
    hourly_profiles[day] = lam_list
    c_night, c_morning, c_day, c_evening = DEFAULT_SHIFTS[day]
    shift_matrix.append([c_night, c_morning, c_day, c_evening])
    
    total_cs = (5.5 * c_night) + (3.0 * c_morning) + (8.5 * c_day) + (7.0 * c_evening)
    baseline_cs = 24.0 * 19
    savings_pct = ((baseline_cs - total_cs) / baseline_cs) * 100
    
    max_rho, max_lq, max_wq = 0.0, 0.0, 0.0
    for h, lam in zip(hours, lam_list):
        if 0 <= h <= 5:
            c = c_night
        elif 6 <= h <= 8:
            c = c_morning
        elif 9 <= h <= 16:
            c = c_day
        else:
            c = c_evening
        rho, pw, lq, wq = erlang_c_metrics(lam, mu, c)
        if rho != float('inf'):
            max_rho = max(max_rho, rho * 100)
        if lq != float('inf'):
            max_lq = max(max_lq, lq)
        if wq != float('inf'):
            max_wq = max(max_wq, wq)
            
    weekly_summary.append({
        "Day": day,
        "Total Arrivals (λ)": sum(lam_list),
        "Peak Hourly Arrivals": max(lam_list),
        "Night (c)": c_night,
        "Morning (c)": c_morning,
        "Daytime (c)": c_day,
        "Evening (c)": c_evening,
        "Counter-Hours": total_cs,
        "Baseline (24×19)": baseline_cs,
        "Savings (%)": round(savings_pct, 1),
        "Max Utilization (ρ %)": round(max_rho, 1),
        "Max Queue (Lq)": round(max_lq, 2),
        "Max Wait Time (Wq, min)": round(max_wq, 2)
    })

df_week = pd.DataFrame(weekly_summary)

st.write("")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Counter Passengers / Flight", f"{passengers_per_flight} passengers")
k2.metric("Service Rate (μ)", f"{mu:.2f} passengers/hr")
k3.metric("Weekly Avg. Savings", f"{df_week['Savings (%)'].mean():.1f}%", f"{df_week['Counter-Hours'].sum():.1f} / {456*7:.0f} counter-hours")
k4.metric("Weekly Max Waiting Time (Wq)", f"{df_week['Max Wait Time (Wq, min)'].max():.2f} min")

st.write("")

def build_savings_chart(sub_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=sub_df["Day"],
            y=sub_df["Counter-Hours"],
            name="Shift Counter-Hours",
            marker_color="#2563EB"
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=sub_df["Day"],
            y=[456] * len(sub_df),
            name="24/7 Baseline (456 h)",
            marker_color="#CBD5E1"
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=sub_df["Day"],
            y=sub_df["Savings (%)"],
            name="Savings Rate (%)",
            mode="lines+markers+text",
            text=[f"{v:.1f}%" for v in sub_df["Savings (%)"]],
            textposition="top center",
            line=dict(color="#059669", width=3),
            marker=dict(size=8)
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title="Weekly Counter-Hour Usage vs. 24/7 Baseline (456 Counter-Hours)",
        barmode="group",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=400,
        margin=dict(l=40, r=40, t=55, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    fig.update_xaxes(categoryorder="array", categoryarray=days)
    fig.update_yaxes(title_text="Counter-Hours", secondary_y=False, range=[0, 520])
    fig.update_yaxes(title_text="Savings (%)", secondary_y=True, range=[0, 100])
    return fig

def build_weekly_demand_chart(active_days):
    fig = go.Figure()
    for day in active_days:
        fig.add_trace(go.Scatter(
            x=hour_labels,
            y=hourly_profiles[day],
            mode="lines",
            name=day,
            line=dict(color=DAY_COLORS[day], width=2.5)
        ))
    fig.update_layout(
        title="Hourly Passenger Arrival Profile Across the Week (λ)",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=400,
        margin=dict(l=40, r=40, t=55, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(title="Hour of Day"),
        yaxis=dict(title="Passengers / Hour (λ)", range=[0, max(max(v) for v in hourly_profiles.values()) * 1.15]),
        font=dict(color="#1E293B")
    )
    return fig

def build_weekly_wq_chart(sub_df):
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=sub_df["Day"],
        y=sub_df["Max Wait Time (Wq, min)"],
        marker_color=[DAY_COLORS[d] for d in sub_df["Day"]],
        text=[f"{v:.2f} min" for v in sub_df["Max Wait Time (Wq, min)"]],
        textposition="outside"
    ))
    fig.update_layout(
        title="Maximum Average Waiting Time (Wq) by Day",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=380,
        margin=dict(l=40, r=40, t=55, b=40),
        yaxis=dict(title="Minutes", range=[0, max(df_week["Max Wait Time (Wq, min)"].max() * 1.3, 1.5)]),
        font=dict(color="#1E293B")
    )
    fig.update_xaxes(categoryorder="array", categoryarray=days)
    return fig

def build_shift_heatmap():
    z = np.array(shift_matrix).T
    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=days,
        y=["Night (00:00–05:30)", "Morning (05:30–08:30)", "Daytime (08:30–17:00)", "Evening (17:00–24:00)"],
        colorscale="Blues",
        text=z,
        texttemplate="%{text}",
        textfont={"size": 14},
        hovertemplate="Day: %{x}<br>Shift: %{y}<br>Counters: %{z}<extra></extra>"
    ))
    fig.update_layout(
        title="Open Counters per Shift Across the Week",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        height=380,
        margin=dict(l=40, r=40, t=55, b=40),
        font=dict(color="#1E293B")
    )
    return fig

b1, b2 = st.columns([1.2, 4])
with b1:
    run_anim = st.button("Run Weekly Live Simulation")

g1, g2 = st.columns(2)
slot_1 = g1.empty()
slot_2 = g2.empty()

g3, g4 = st.columns(2)
slot_3 = g3.empty()
slot_4 = g4.empty()

if run_anim:
    for i in range(1, len(days) + 1):
        sub_df = df_week.iloc[:i]
        active_days = days[:i]
        slot_1.plotly_chart(build_savings_chart(sub_df), use_container_width=True)
        slot_2.plotly_chart(build_weekly_demand_chart(active_days), use_container_width=True)
        slot_3.plotly_chart(build_weekly_wq_chart(sub_df), use_container_width=True)
        slot_4.plotly_chart(build_shift_heatmap(), use_container_width=True)
        time.sleep(0.45)
else:
    slot_1.plotly_chart(build_savings_chart(df_week), use_container_width=True)
    slot_2.plotly_chart(build_weekly_demand_chart(days), use_container_width=True)
    slot_3.plotly_chart(build_weekly_wq_chart(df_week), use_container_width=True)
    slot_4.plotly_chart(build_shift_heatmap(), use_container_width=True)

st.subheader("Weekly Summary & Erlang C Performance Table")
st.dataframe(df_week, use_container_width=True, hide_index=True)
