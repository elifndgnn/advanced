import streamlit as st
import pandas as pd
import numpy as np
import math
import time
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AJet ESB Check-in Model", layout="wide")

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
    sum_terms = sum((a ** n) / math.factorial(n) for n in range(c))
    last_term = (a ** c) / (math.factorial(c) * (1.0 - rho))
    p0 = 1.0 / (sum_terms + last_term)
    pw = last_term * p0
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
    "Night": [3, 0, 0, 0, 0, 0, 0],
    "Morning": [13, 19, 17, 13, 19, 17, 15],
    "Daytime": [7, 8, 8, 6, 7, 7, 5],
    "Evening": [9, 9, 10, 12, 11, 9, 11],
    "Counter-Hours": [178.0, 188.0, 189.0, 174.0, 193.5, 173.5, 164.5],
})
df_daily["Savings (%)"] = (1.0 - df_daily["Counter-Hours"] / BASELINE_HOURS) * 100.0

base_shifts = [
    ("Night (All Week)", 0, 0),
    ("Night (Mon 05:00)", 57, 3),
    ("Morning (Tue–Fri)", 570, 19),
    ("Morning (Wed–Sat)", 513, 17),
    ("Morning (Sun)", 456, 15),
    ("Morning (Mon–Thu)", 399, 13),
    ("Daytime (Tue–Wed–Thu)", 228, 8),
    ("Daytime (Mon–Fri–Sat)", 190, 7),
    ("Daytime (Sun)", 133, 5),
    ("Evening (Thu)", 361, 12),
    ("Evening (Fri–Sun)", 323, 11),
    ("Evening (Wed)", 285, 10),
    ("Evening (Mon–Tue–Sat)", 266, 9),
]

st.title("AJet ESB Check-in Queueing Model (M/M/c)")
st.markdown(
    f"Dec 21–27, 2026  |  **212 Flights**  |  **{AVG_SEATS:.2f} Seats**  |  "
    f"**{LOAD_FACTOR*100:.1f}%** Load Factor  |  **{SERVICE_TIME_MIN:.1f} min** Service Time"
)

c_in1, c_in2, c_in3 = st.columns([1.2, 1.2, 2])
with c_in1:
    counter_use = st.number_input("Kontuarı kullanan yolcu oranı (%)", min_value=1, max_value=100, value=BASE_USE, step=1)
with c_in2:
    target_wq = st.number_input("Hedef maks. bekleme süresi Wq (dk)", min_value=0.1, max_value=15.0, value=2.0, step=0.1)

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
        "Shift / Day": name,
        "λ": round(lam, 1),
        "c": c,
        "Min c (Target)": rec_c,
        "a": round(a, 2),
        "ρ (%)": round(rho, 1) if np.isfinite(rho) else np.nan,
        "Pw (%)": round(pw, 1),
        "Lq": round(lq, 2) if pd.notna(lq) else np.nan,
        "Wq (min)": round(wq, 2) if pd.notna(wq) else np.nan,
        "Δ Wq vs 45%": round(wq - base_wq, 2) if (pd.notna(wq) and base_lam > 0) else np.nan,
        "Status": status,
        "_base_wq": base_wq,
    })

df_erlang = pd.DataFrame(rows)
active_df = df_erlang[df_erlang["λ"] > 0].copy()
valid_wq = active_df["Wq (min)"].dropna()
unstable_count = int((active_df["Status"] == "Unstable").sum())
over_target_count = int((active_df["Status"] == "Over Target").sum())

k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Passengers / Flight",
    f"{pax_per_flight:.1f}",
    f"{pax_per_flight - base_pax:+.1f} vs. {BASE_USE}%" if diff_from_base != 0 else f"Baseline ({BASE_USE}%)"
)
k2.metric("Service Rate (μ)", f"{MU:.2f} / hr", f"Max safe use: ~{safe_use_limit:.1f}%")
k3.metric("Savings Range", f"{df_daily['Savings (%)'].min():.1f}% – {df_daily['Savings (%)'].max():.1f}%", f"vs. {BASELINE_HOURS} h/day")

if unstable_count > 0:
    k4.metric("Queue Status", f"{unstable_count} Unstable", "ρ ≥ 100%", delta_color="inverse")
else:
    max_wq = valid_wq.max() if len(valid_wq) > 0 else 0.0
    k4.metric("Max Wait (Wq)", f"{max_wq:.2f} min", f"{max_wq - base_max_wq:+.2f} min vs. {BASE_USE}%", delta_color="inverse")

if unstable_count > 0:
    st.warning(f"**%{counter_use}** oranında **{unstable_count}** vardiya grubu kapasite sınırını (ρ ≥ %100) aşıyor. Tablodaki **Min c (Target)** sütununu inceleyin.")
elif over_target_count > 0:
    st.warning(f"**%{counter_use}** oranında tüm vardiyalar kararlı ancak **{over_target_count}** grup **{target_wq:.1f} dk** hedefini aşıyor.")
elif counter_use < BASE_USE:
    st.info(f"**%{counter_use}** oranında yolcu gelişleri azalır ve tüm vardiyalar **{target_wq:.1f} dk** hedefinin altında kalır.")

st.write("")

def build_savings_chart(sub_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=sub_df["Counter-Hours"], name="Shift Plan", marker_color="#2563EB"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=[BASELINE_HOURS] * len(sub_df), name=f"Baseline ({BASELINE_HOURS} h)", marker_color="#CBD5E1"),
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
        title="Counter-Hours vs. Baseline",
        barmode="group", template="plotly_white", paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC",
        height=400, margin=dict(l=40, r=40, t=55, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    fig.update_xaxes(categoryorder="array", categoryarray=df_daily["Day"].tolist())
    fig.update_yaxes(title_text="Hours", secondary_y=False, range=[0, 520])
    fig.update_yaxes(title_text="%", secondary_y=True, range=[0, 100])
    return fig

def build_wq_chart(sub_df):
    y_max = max(valid_wq.max() if len(valid_wq) > 0 else 2.0, base_max_wq, target_wq) * 1.28
    stable_df = sub_df[sub_df["Status"] != "Unstable"]
    unstable_df = sub_df[sub_df["Status"] == "Unstable"]

    fig = go.Figure()
    if len(stable_df) > 0:
        colors = ["#059669" if s == "OK" else "#D97706" for s in stable_df["Status"]]
        fig.add_trace(go.Bar(
            x=stable_df["Shift / Day"],
            y=stable_df["Wq (min)"],
            name=f"{counter_use}% Counter Use",
            marker_color=colors,
            text=[f"{v:.2f}" for v in stable_df["Wq (min)"]],
            textposition="outside"
        ))
    if len(unstable_df) > 0:
        fig.add_trace(go.Bar(
            x=unstable_df["Shift / Day"],
            y=[y_max * 0.92] * len(unstable_df),
            name="Unstable (ρ ≥ 100%)",
            marker=dict(color="#DC2626", pattern=dict(shape="/")),
            text=["Unstable"] * len(unstable_df),
            textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color="#FFFFFF", size=11)
        ))
    fig.add_trace(go.Scatter(
        x=sub_df["Shift / Day"],
        y=sub_df["_base_wq"],
        name=f"Baseline ({BASE_USE}%)",
        mode="lines+markers",
        line=dict(color="#64748B", width=2, dash="dash"),
        marker=dict(size=6)
    ))
    fig.add_hline(y=target_wq, line_dash="dot", line_color="#1D4ED8", annotation_text=f"Target: {target_wq:.1f} min")
    fig.update_layout(
        title=f"Waiting Time (Wq, min) — {counter_use}% vs. {BASE_USE}%",
        template="plotly_white", paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC",
        height=400, margin=dict(l=40, r=40, t=55, b=95),
        xaxis=dict(categoryorder="array", categoryarray=active_df["Shift / Day"].tolist()),
        yaxis=dict(title="Minutes", range=[0, y_max]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    return fig

b1, b2 = st.columns([1.2, 4])
with b1:
    run_anim = st.button("Animate Charts")

g1, g2 = st.columns(2)
slot_1 = g1.empty()
slot_2 = g2.empty()

if run_anim:
    for i in range(1, len(df_daily) + 1):
        slot_1.plotly_chart(build_savings_chart(df_daily.iloc[:i]), width="stretch")
        j = min(int(round(i * len(active_df) / len(df_daily))), len(active_df))
        slot_2.plotly_chart(build_wq_chart(active_df.iloc[:j]), width="stretch")
        time.sleep(0.35)
else:
    slot_1.plotly_chart(build_savings_chart(df_daily), width="stretch")
    slot_2.plotly_chart(build_wq_chart(active_df), width="stretch")

st.subheader("Daily Shift Plan (Baseline 45%)")
st.dataframe(df_daily, width="stretch", hide_index=True)

st.subheader(f"Erlang C Results ({counter_use}% Counter Use)")
display_cols = ["Shift / Day", "λ", "c", "Min c (Target)", "a", "ρ (%)", "Pw (%)", "Lq", "Wq (min)", "Δ Wq vs 45%", "Status"]
st.dataframe(df_erlang[display_cols], width="stretch", hide_index=True)

with st.expander("Model Assumptions & Limitations"):
    st.markdown("""
    - **Queueing Model (M/M/c):** Assumes Poisson arrivals (constant arrival rate within the peak hour), exponential service times, FIFO discipline, infinite queue capacity, and no balking/reneging.
    - **Time Aggregation:** In real airport operations, arrivals cluster around flight departure banks; hourly peak averages may slightly smooth out 15–30 minute micro-peaks.
    - **Night Shift (Monday 05:00):** Included separately (`c = 3`, `λ = 57`) because the 05:00 arrival wave falls inside the `00:00–05:30` night block in the Excel schedule.
    - **Animation:** The **Animate Charts** button progressively draws the weekly analytical results and is not a discrete-event simulation (SimPy).
    """)

st.subheader("Erlang C (M/M/c) Queueing Results by Shift Group")
st.dataframe(df_erlang, use_container_width=True, hide_index=True)

