import streamlit as st
import pandas as pd
import numpy as np
import math
import time
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="AJet ESB Check in Capacity Model",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
    <style>
    .stApp {
        background-color: #F4F7FB;
        color: #1E293B;
    }
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2.5rem;
        max-width: 1400px;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #1D4ED8;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetricLabel"] p {
        color: #475569 !important;
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    div[data-testid="stMetricValue"] div {
        color: #0F172A !important;
        font-size: 1.6rem !important;
        font-weight: 700 !important;
    }
    h1 {
        color: #0F172A !important;
        font-weight: 800 !important;
        letter-spacing: -0.02em;
        margin-bottom: 0.25rem !important;
    }
    h2, h3 {
        color: #0F172A !important;
        font-weight: 700 !important;
    }
    .subtitle {
        color: #475569;
        font-size: 0.98rem;
        margin-bottom: 1.25rem;
    }
    .stButton > button {
        background-color: #1D4ED8;
        color: #FFFFFF !important;
        border-radius: 8px;
        border: none;
        padding: 0.6rem 1.2rem;
        font-weight: 600;
        width: 100%;
        box-shadow: 0 2px 4px rgba(29, 78, 216, 0.2);
    }
    .stButton > button:hover {
        background-color: #1E40AF;
        color: #FFFFFF !important;
    }
    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        color: #475569 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #1D4ED8 !important;
    }
    </style>
""", unsafe_allow_html=True)

BASE_USE = 45
AVG_SEATS = 197.69
LOAD_FACTOR = 0.859
SERVICE_TIME_MIN = 1.8
MU = 60.0 / SERVICE_TIME_MIN
BASELINE_HOURS = 24 * 19

def erlang_c(lam, c, mu=MU):
    if lam <= 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    if c <= 0:
        return lam / mu, float("inf"), 100.0, np.nan, np.nan
    a = lam / mu
    rho = a / c
    if rho >= 1.0:
        return a, rho * 100.0, 100.0, np.nan, np.nan
    b = 1.0
    for n in range(1, c + 1):
        b = a * b / (n + a * b)
    pw = b / (1.0 - rho * (1.0 - b))
    lq = pw * (rho / (1.0 - rho))
    wq = (lq / lam) * 60.0
    return a, rho * 100.0, pw * 100.0, lq, wq

def find_min_counters(lam, target_wq_min, mu=MU):
    if lam <= 0:
        return 0
    c = max(1, math.floor(lam / mu) + 1)
    while True:
        _, rho, _, _, wq = erlang_c(lam, c, mu)
        if not np.isnan(wq) and rho < 100.0 and wq <= target_wq_min:
            return c
        c += 1
        if c > 100:
            return c

df_daily = pd.DataFrame({
    "Day": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "Night": [0, 0, 0, 0, 0, 0, 0],
    "Morning": [13, 19, 17, 13, 19, 17, 15],
    "Daytime": [7, 8, 8, 8, 7, 7, 5],
    "Evening": [9, 9, 10, 12, 11, 9, 11],
})
df_daily["Counter Hours"] = (
    5.5 * df_daily["Night"]
    + 3.0 * df_daily["Morning"]
    + 8.5 * df_daily["Daytime"]
    + 7.0 * df_daily["Evening"]
)
df_daily["Savings (%)"] = (1.0 - df_daily["Counter Hours"] / BASELINE_HOURS) * 100.0

df_shift_matrix = pd.DataFrame({
    "Shift Block": [
        "Night (00:00 to 05:30)",
        "Morning Peak (05:30 to 08:30)",
        "Daytime (08:30 to 17:00)",
        "Evening (17:00 to 24:00)",
        "Total Counter Hours",
        "Savings Rate (%)"
    ],
    "Monday":    [0, 13, 7, 9, 161.5, round((1 - 161.5 / BASELINE_HOURS) * 100, 1)],
    "Tuesday":   [0, 19, 8, 9, 188.0, round((1 - 188.0 / BASELINE_HOURS) * 100, 1)],
    "Wednesday": [0, 17, 8, 10, 189.0, round((1 - 189.0 / BASELINE_HOURS) * 100, 1)],
    "Thursday":  [0, 13, 8, 12, 191.0, round((1 - 191.0 / BASELINE_HOURS) * 100, 1)],
    "Friday":    [0, 19, 7, 11, 193.5, round((1 - 193.5 / BASELINE_HOURS) * 100, 1)],
    "Saturday":  [0, 17, 7, 9, 173.5, round((1 - 173.5 / BASELINE_HOURS) * 100, 1)],
    "Sunday":    [0, 15, 5, 11, 164.5, round((1 - 164.5 / BASELINE_HOURS) * 100, 1)],
})

base_shifts = [
    ("Night (All Week)", 0, 0),
    ("Morning (Tue, Fri)", 570, 19),
    ("Morning (Wed, Sat)", 513, 17),
    ("Morning (Sun)", 456, 15),
    ("Morning (Mon, Thu)", 399, 13),
    ("Daytime (Tue, Wed, Thu)", 228, 8),
    ("Daytime (Mon, Fri, Sat)", 190, 7),
    ("Daytime (Sun)", 133, 5),
    ("Evening (Thu)", 361, 12),
    ("Evening (Fri, Sun)", 323, 11),
    ("Evening (Wed)", 285, 10),
    ("Evening (Mon, Tue, Sat)", 266, 9),
]

st.title("AJet Ankara Esenboğa (ESB) Check in Capacity Model")
st.markdown(
    f"<div class='subtitle'>"
    f"Dec 21 to 27, 2026 Winter Schedule &nbsp;|&nbsp; <b>212 Domestic Flights</b> &nbsp;|&nbsp; "
    f"<b>{AVG_SEATS:.2f}</b> Avg. Seats &nbsp;|&nbsp; <b>{LOAD_FACTOR*100:.1f}%</b> Load Factor &nbsp;|&nbsp; "
    f"<b>{SERVICE_TIME_MIN:.1f} min</b> Service Time &nbsp;|&nbsp; M/M/c (Erlang C)"
    f"</div>",
    unsafe_allow_html=True
)

with st.container(border=True):
    c_in1, c_in2, c_in3 = st.columns([1.2, 1.2, 1.0])
    with c_in1:
        counter_use = st.number_input(
            "Counter Usage Rate (%)",
            min_value=1, max_value=100, value=BASE_USE, step=1
        )
    with c_in2:
        target_wq = st.number_input(
            "Target Max Waiting Time Wq (min)",
            min_value=0.1, max_value=15.0, value=2.0, step=0.1
        )
    with c_in3:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        run_anim = st.button("Animate Charts")

scale = counter_use / BASE_USE
pax_per_flight = AVG_SEATS * LOAD_FACTOR * (counter_use / 100.0)
base_pax = AVG_SEATS * LOAD_FACTOR * (BASE_USE / 100.0)
diff_from_base = counter_use - BASE_USE

safe_use_limit = min((c * MU * BASE_USE) / base_lam for _, base_lam, c in base_shifts if base_lam > 0)
base_max_wq = max(erlang_c(l, c)[4] for _, l, c in base_shifts if l > 0)

rows = []
for name, base_lam, c in base_shifts:
    lam = base_lam * scale
    a, rho, pw, lq, wq = erlang_c(lam, c)
    _, _, _, _, base_wq = erlang_c(base_lam, c)
    rec_c = find_min_counters(lam, target_wq)

    if lam <= 0:
        status = "Closed"
    elif np.isnan(wq):
        status = "Unstable"
    elif wq > target_wq:
        status = "Over Target"
    else:
        status = "OK"

    rows.append({
        "Shift / Day Group": name,
        "Arrival Rate (λ)": round(lam, 1),
        "Counters (c)": c,
        "Min c (Target)": rec_c,
        "Workload (a)": round(a, 2),
        "Utilization (ρ %)": round(rho, 1) if np.isfinite(rho) else np.nan,
        "Wait Prob. (Pw %)": round(pw, 1),
        "Avg. Queue (Lq)": round(lq, 2) if pd.notna(lq) else np.nan,
        "Wait Time (Wq, min)": round(wq, 2) if pd.notna(wq) else np.nan,
        "Δ Wq vs 45%": round(wq - base_wq, 2) if (pd.notna(wq) and base_lam > 0) else np.nan,
        "Status": status,
        "_base_wq": base_wq,
    })

df_erlang = pd.DataFrame(rows)
active_df = df_erlang[df_erlang["Arrival Rate (λ)"] > 0].copy()
valid_wq = active_df["Wait Time (Wq, min)"].dropna()
unstable_count = int((active_df["Status"] == "Unstable").sum())
over_target_count = int((active_df["Status"] == "Over Target").sum())

st.write("")
k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Passengers / Flight",
    f"{pax_per_flight:.1f}",
    f"{pax_per_flight - base_pax:+.1f} vs. {BASE_USE}%" if diff_from_base != 0 else f"Baseline ({BASE_USE}%)"
)
k2.metric("Service Rate (μ)", f"{MU:.2f} / hr", f"Max safe use: ~{safe_use_limit:.1f}%")
k3.metric(
    "Daily Savings Range",
    f"{df_daily['Savings (%)'].min():.1f}% to {df_daily['Savings (%)'].max():.1f}%",
    f"vs. {BASELINE_HOURS} counter hours"
)
if unstable_count > 0:
    k4.metric("Queue Status", f"{unstable_count} Unstable", "ρ ≥ 100%", delta_color="inverse")
else:
    max_wq = valid_wq.max() if len(valid_wq) > 0 else 0.0
    k4.metric("Max Wait Time (Wq)", f"{max_wq:.2f} min", f"{max_wq - base_max_wq:+.2f} min vs. {BASE_USE}%", delta_color="inverse")

if unstable_count > 0:
    st.warning(
        f"At **{counter_use}%** counter usage, **{unstable_count}** shift group(s) exceed 100% utilization (ρ ≥ 100%). "
        f"Refer to the **Min c (Target)** column in the Shift & Queueing Tables tab for recommended counter counts."
    )
elif over_target_count > 0:
    st.warning(
        f"At **{counter_use}%** counter usage, all shifts are stable, but **{over_target_count}** group(s) exceed "
        f"the **{target_wq:.1f} min** waiting time target."
    )
elif counter_use < BASE_USE:
    st.info(
        f"At **{counter_use}%** counter usage, passenger arrivals drop below baseline and all shifts stay "
        f"within the **{target_wq:.1f} min** target."
    )

st.write("")
st.subheader("Summary Counter Plan by Shift Block (Baseline 45%)")
st.dataframe(df_shift_matrix, width="stretch", hide_index=True)

def build_savings_chart(sub_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=sub_df["Day"], y=sub_df["Counter Hours"],
            name="Shift Plan", marker_color="#1D4ED8"
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            x=sub_df["Day"], y=[BASELINE_HOURS] * len(sub_df),
            name=f"24/7 Baseline ({BASELINE_HOURS} h)", marker_color="#CBD5E1"
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=sub_df["Day"], y=sub_df["Savings (%)"],
            name="Savings (%)", mode="lines+markers+text",
            text=[f"{v:.1f}%" for v in sub_df["Savings (%)"]],
            textposition="top center",
            line=dict(color="#059669", width=3),
            marker=dict(size=8)
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title=dict(text="Counter Hours vs. 24/7 Baseline", font=dict(size=16, color="#0F172A")),
        barmode="group",
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=430,
        margin=dict(l=40, r=40, t=65, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    fig.update_xaxes(categoryorder="array", categoryarray=df_daily["Day"].tolist())
    fig.update_yaxes(title_text="Counter Hours", secondary_y=False, range=[0, 530])
    fig.update_yaxes(title_text="Savings (%)", secondary_y=True, range=[0, 100])
    return fig

def build_wq_chart(sub_df):
    y_max = max(valid_wq.max() if len(valid_wq) > 0 else 2.0, base_max_wq, target_wq) * 1.3
    stable_df = sub_df[sub_df["Status"] != "Unstable"]
    unstable_df = sub_df[sub_df["Status"] == "Unstable"]

    fig = go.Figure()
    if len(stable_df) > 0:
        colors = ["#059669" if s == "OK" else "#D97706" for s in stable_df["Status"]]
        fig.add_trace(go.Bar(
            x=stable_df["Shift / Day Group"],
            y=stable_df["Wait Time (Wq, min)"],
            name=f"{counter_use}% Counter Use",
            marker_color=colors,
            text=[f"{v:.2f}" for v in stable_df["Wait Time (Wq, min)"]],
            textposition="outside"
        ))
    if len(unstable_df) > 0:
        fig.add_trace(go.Bar(
            x=unstable_df["Shift / Day Group"],
            y=[y_max * 0.90] * len(unstable_df),
            name="Unstable (ρ ≥ 100%)",
            marker=dict(color="#DC2626", pattern=dict(shape="/")),
            text=["Unstable"] * len(unstable_df),
            textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color="#FFFFFF", size=11)
        ))
    fig.add_trace(go.Scatter(
        x=sub_df["Shift / Day Group"],
        y=sub_df["_base_wq"],
        name=f"Baseline ({BASE_USE}%)",
        mode="lines+markers",
        line=dict(color="#64748B", width=2, dash="dash"),
        marker=dict(size=6)
    ))
    fig.add_hline(
        y=target_wq, line_dash="dot", line_color="#1D4ED8",
        annotation_text=f"Target: {target_wq:.1f} min",
        annotation_position="top left"
    )
    fig.update_layout(
        title=dict(text=f"Average Waiting Time (Wq): {counter_use}% vs. {BASE_USE}%", font=dict(size=16, color="#0F172A")),
        template="plotly_white",
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#F8FAFC",
        height=430,
        margin=dict(l=40, r=40, t=65, b=105),
        xaxis=dict(categoryorder="array", categoryarray=active_df["Shift / Day Group"].tolist(), tickangle=-30),
        yaxis=dict(title="Minutes", range=[0, y_max]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    return fig

st.write("")
tab1, tab2, tab3 = st.tabs(["Analytics & Charts", "Shift & Queueing Tables", "Methodology & Assumptions"])

with tab1:
    g1, g2 = st.columns(2)
    slot_1 = g1.empty()
    slot_2 = g2.empty()

    if run_anim:
        for i in range(1, len(df_daily) + 1):
            slot_1.plotly_chart(build_savings_chart(df_daily.iloc[:i]), width="stretch")
            j = min(int(round(i * len(active_df) / len(df_daily))), len(active_df))
            slot_2.plotly_chart(build_wq_chart(active_df.iloc[:j]), width="stretch")
            time.sleep(0.32)
    else:
        slot_1.plotly_chart(build_savings_chart(df_daily), width="stretch")
        slot_2.plotly_chart(build_wq_chart(active_df), width="stretch")

with tab2:
    st.subheader(f"Erlang C (M/M/c) Queueing Results ({counter_use}% Counter Use)")
    display_cols = [
        "Shift / Day Group", "Arrival Rate (λ)", "Counters (c)", "Min c (Target)",
        "Workload (a)", "Utilization (ρ %)", "Wait Prob. (Pw %)", "Avg. Queue (Lq)",
        "Wait Time (Wq, min)", "Δ Wq vs 45%", "Status"
    ]
    st.dataframe(df_erlang[display_cols], width="stretch", hide_index=True)

with tab3:
    st.markdown("""
    **Model Assumptions & Scope**
    * **Queueing System (M/M/c):** Assumes Poisson passenger arrivals within each peak hour, exponential service times, first in first out (FIFO) queue discipline, common use check in counters, infinite queue capacity, and no balking or reneging.
    * **Time Aggregation:** Because passengers arrive in waves prior to departure banks, hourly peak averages may slightly smooth out short 15 to 30 minute micro peaks.
    * **Chart Animation:** The **Animate Charts** button progressively draws the weekly analytical results across days and shift groups; it is a visual animation of the Erlang C outputs rather than a discrete event simulation.
    """)
