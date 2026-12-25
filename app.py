import streamlit as st
import pandas as pd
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
    h1, h2, h3 {
        color: #0F172A !important;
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
    }
    </style>
""", unsafe_allow_html=True)

df_daily = pd.DataFrame({
    "Day": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "Night (00:00–05:30)": [3, 0, 0, 0, 0, 0, 0],
    "Morning (05:30–08:30)": [13, 19, 17, 13, 19, 17, 15],
    "Daytime (08:30–17:00)": [7, 8, 8, 6, 7, 7, 5],
    "Evening (17:00–24:00)": [9, 9, 10, 12, 11, 9, 11],
    "Total Counter-Hours": [178.0, 188.0, 189.0, 174.0, 193.5, 173.5, 164.5],
    "Savings (%)": [61.0, 58.8, 58.6, 61.8, 57.6, 62.0, 63.9],
})

df_erlang = pd.DataFrame([
    ["Night (All Week)", 0, 0, 0.00, 0.0, 0.0, 0.00, 0.00],
    ["Morning (Tue–Fri)", 570, 19, 17.10, 90.0, 56.0, 5.04, 0.53],
    ["Morning (Wed–Sat)", 513, 17, 15.39, 90.5, 59.9, 5.73, 0.67],
    ["Morning (Sun)", 456, 15, 13.68, 91.2, 64.4, 6.68, 0.88],
    ["Morning (Mon–Thu)", 399, 13, 11.97, 92.1, 69.6, 8.09, 1.22],
    ["Daytime (Tue–Wed–Thu)", 228, 8, 6.84, 85.5, 58.5, 3.45, 0.91],
    ["Daytime (Mon–Fri–Sat)", 190, 7, 5.70, 81.4, 51.6, 2.26, 0.72],
    ["Daytime (Sun)", 133, 5, 3.99, 79.8, 55.0, 2.17, 0.98],
    ["Evening (Thu)", 361, 12, 10.83, 90.3, 64.8, 6.00, 1.00],
    ["Evening (Fri–Sun)", 323, 11, 9.69, 88.1, 59.7, 4.42, 0.82],
    ["Evening (Wed)", 285, 10, 8.55, 85.5, 54.3, 3.20, 0.67],
    ["Evening (Mon–Tue–Sat)", 266, 9, 7.98, 88.7, 64.7, 5.06, 1.14],
], columns=[
    "Shift / Day Group", "Peak Arrivals (λ)", "Counters (c)",
    "Workload (a)", "Utilization (ρ %)", "Wait Prob. (Pw %)",
    "Avg. Queue (Lq)", "Wait Time (Wq, min)"
])

st.title("AJet Ankara Esenboğa (ESB) Check-in Capacity & Queueing Results")
st.markdown("December 21–27, 2026 Winter Schedule  |  **212 Domestic Flights**  |  Fleet Avg.: **197.69 seats**  |  Load Factor: **85.9%**  |  Counter Usage: **45%**  |  Processing Time: **1.8 min**")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Counter Passengers / Flight", "76 passengers")
k2.metric("Service Rate (μ)", "33.33 passengers/hr")
k3.metric("Weekly Savings Range", "57.6% – 63.9%", "vs. 456 counter-hours/day")
k4.metric("Max Avg. Waiting Time (Wq)", "1.22 min", "Min active: 0.53 min")

st.write("")

def build_savings_chart(sub_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=sub_df["Total Counter-Hours"], name="Shift Plan (Counter-Hours)", marker_color="#2563EB"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=[456] * len(sub_df), name="24/7 Baseline (456 h)", marker_color="#CBD5E1"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=sub_df["Day"], y=sub_df["Savings (%)"],
            name="Savings (%)", mode="lines+markers+text",
            text=[f"{v:.1f}%" for v in sub_df["Savings (%)"]],
            textposition="top center", line=dict(color="#059669", width=3), marker=dict(size=8)
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title="Weekly Counter-Hour Usage vs. 24/7 Baseline (19 × 24 = 456 h)",
        barmode="group", template="plotly_white", paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC",
        height=400, margin=dict(l=40, r=40, t=55, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    fig.update_xaxes(categoryorder="array", categoryarray=df_daily["Day"].tolist())
    fig.update_yaxes(title_text="Counter-Hours", secondary_y=False, range=[0, 520])
    fig.update_yaxes(title_text="Savings (%)", secondary_y=True, range=[0, 100])
    return fig

def build_wq_chart(sub_df):
    fig = go.Figure(go.Bar(
        x=sub_df["Shift / Day Group"],
        y=sub_df["Wait Time (Wq, min)"],
        marker_color="#059669",
        text=[f"{v:.2f}" for v in sub_df["Wait Time (Wq, min)"]],
        textposition="outside"
    ))
    fig.update_layout(
        title="Average Waiting Time (Wq, min) by Shift & Day Group",
        template="plotly_white", paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC",
        height=400, margin=dict(l=40, r=40, t=55, b=90),
        yaxis=dict(title="Minutes", range=[0, 1.5]),
        font=dict(color="#1E293B")
    )
    return fig

b1, b2 = st.columns([1.2, 4])
with b1:
    run_anim = st.button("Run Weekly Simulation")

g1, g2 = st.columns(2)
slot_1 = g1.empty()
slot_2 = g2.empty()

active_erlang = df_erlang[df_erlang["Peak Arrivals (λ)"] > 0]

if run_anim:
    for i in range(1, len(df_daily) + 1):
        slot_1.plotly_chart(build_savings_chart(df_daily.iloc[:i]), use_container_width=True)
        j = min(int(round(i * len(active_erlang) / len(df_daily))), len(active_erlang))
        slot_2.plotly_chart(build_wq_chart(active_erlang.iloc[:j]), use_container_width=True)
        time.sleep(0.45)
else:
    slot_1.plotly_chart(build_savings_chart(df_daily), use_container_width=True)
    slot_2.plotly_chart(build_wq_chart(active_erlang), use_container_width=True)

st.subheader("Daily Shift Counter Plan & Savings Summary")
st.dataframe(df_daily, use_container_width=True, hide_index=True)

st.subheader("Erlang C (M/M/c) Queueing Results by Shift Group")
st.dataframe(df_erlang, use_container_width=True, hide_index=True)

