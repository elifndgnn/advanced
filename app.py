import streamlit as st
import pandas as pd
import math
import time
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AJet ESB Check-in", layout="wide")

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

def erlang_c(lam, c, mu=60.0 / 1.8):
    if lam <= 0 or c <= 0:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    a = lam / mu
    rho = a / c
    if rho >= 1:
        return a, rho * 100, 100.0, None, None
    sum_terms = sum((a**n) / math.factorial(n) for n in range(c))
    last_term = (a**c) / (math.factorial(c) * (1 - rho))
    p0 = 1.0 / (sum_terms + last_term)
    pw = last_term * p0
    lq = pw * (rho / (1 - rho))
    wq = (lq / lam) * 60.0
    return a, rho * 100, pw * 100, lq, wq

df_daily = pd.DataFrame({
    "Day": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "Night": [3, 0, 0, 0, 0, 0, 0],
    "Morning": [13, 19, 17, 13, 19, 17, 15],
    "Daytime": [7, 8, 8, 6, 7, 7, 5],
    "Evening": [9, 9, 10, 12, 11, 9, 11],
    "Counter-Hours": [178.0, 188.0, 189.0, 174.0, 193.5, 173.5, 164.5],
    "Savings (%)": [61.0, 58.8, 58.6, 61.8, 57.6, 62.0, 63.9],
})

base_shifts = [
    ("Night (All Week)", 0, 0),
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

st.title("AJet ESB Check-in Simulation")
st.markdown("Dec 21–27, 2026  |  **212 Flights**  |  **197.69 Seats**  |  **85.9%** Load Factor  |  **1.8 min** Service Time")

c_in1, c_in2 = st.columns([1, 3])
with c_in1:
    counter_use = st.number_input("Counter Use (%)", min_value=1, max_value=100, value=45, step=1)

pax_per_flight = round(197.69 * 0.859 * (counter_use / 100.0))
diff_from_base = counter_use - 45
scale = pax_per_flight / 76.0 if pax_per_flight > 0 else 0.0

rows = []
for name, base_lam, c in base_shifts:
    lam = round(base_lam * scale)
    a, rho, pw, lq, wq = erlang_c(lam, c)
    _, _, _, _, base_wq = erlang_c(base_lam, c)
    if wq is not None and base_lam > 0:
        wq_diff = f"{wq - base_wq:+.2f}"
    elif base_lam == 0:
        wq_diff = "0.00"
    else:
        wq_diff = "Unstable"
    rows.append({
        "Shift / Day": name,
        "λ": lam,
        "c": c,
        "a": round(a, 2),
        "ρ (%)": round(rho, 1),
        "Pw (%)": round(pw, 1),
        "Lq": round(lq, 2) if lq is not None else "Unstable",
        "Wq (min)": round(wq, 2) if wq is not None else "Unstable",
        "Δ Wq vs 45%": wq_diff,
        "Wq_num": wq if wq is not None else None,
        "Base_Wq": base_wq,
    })

df_erlang = pd.DataFrame(rows)
valid_wq = df_erlang[(df_erlang["λ"] > 0) & (df_erlang["Wq_num"].notna())]["Wq_num"]
unstable_count = df_erlang["Wq_num"].isna().sum()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Passengers / Flight", f"{pax_per_flight}", f"{pax_per_flight - 76:+d} vs. 45%" if diff_from_base != 0 else "Baseline (45%)")
k2.metric("Service Rate (μ)", "33.33 / hr")
k3.metric("Savings Range", "57.6% – 63.9%", "vs. 456 h/day")
if unstable_count > 0:
    k4.metric("Queue Status", f"{unstable_count} Unstable", "ρ ≥ 100%", delta_color="inverse")
else:
    max_wq = valid_wq.max() if len(valid_wq) > 0 else 0.0
    k4.metric("Max Wait (Wq)", f"{max_wq:.2f} min", f"{max_wq - 1.22:+.2f} min vs. 45%", delta_color="inverse")

if unstable_count > 0:
    st.warning(f"At **{counter_use}%** counter use ({diff_from_base:+d}% vs. baseline), **{unstable_count}** shift group(s) exceed 100% utilization (ρ ≥ 100%).")
elif counter_use < 45:
    st.info(f"At **{counter_use}%** counter use ({diff_from_base:+d}% vs. baseline), passenger arrivals decrease and waiting times drop across all shifts.")
elif counter_use > 45:
    st.warning(f"At **{counter_use}%** counter use ({diff_from_base:+d}% vs. baseline), all shifts remain stable but waiting times increase.")

st.write("")

def build_savings_chart(sub_df):
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=sub_df["Counter-Hours"], name="Shift Plan", marker_color="#2563EB"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(x=sub_df["Day"], y=[456] * len(sub_df), name="Baseline (456 h)", marker_color="#CBD5E1"),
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
    vals = sub_df["Wq_num"].fillna(0)
    colors = ["#059669" if pd.notna(v) else "#DC2626" for v in sub_df["Wq_num"]]
    labels = [f"{v:.2f}" if pd.notna(v) else "Unstable" for v in sub_df["Wq_num"]]
    max_val = max(valid_wq.max() if len(valid_wq) > 0 else 1.5, 1.22)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=sub_df["Shift / Day"],
        y=vals,
        name=f"{counter_use}% Counter Use",
        marker_color=colors,
        text=labels,
        textposition="outside"
    ))
    fig.add_trace(go.Scatter(
        x=sub_df["Shift / Day"],
        y=sub_df["Base_Wq"],
        name="Baseline (45%)",
        mode="lines+markers",
        line=dict(color="#64748B", width=2, dash="dash"),
        marker=dict(size=6)
    ))
    fig.update_layout(
        title=f"Waiting Time (Wq, min) — {counter_use}% vs. 45%",
        template="plotly_white", paper_bgcolor="#FFFFFF", plot_bgcolor="#F8FAFC",
        height=400, margin=dict(l=40, r=40, t=55, b=90),
        yaxis=dict(title="Minutes", range=[0, max_val * 1.28]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        font=dict(color="#1E293B")
    )
    return fig

b1, b2 = st.columns([1.2, 4])
with b1:
    run_anim = st.button("Run Simulation")

g1, g2 = st.columns(2)
slot_1 = g1.empty()
slot_2 = g2.empty()

active_erlang = df_erlang[df_erlang["λ"] > 0]

if run_anim:
    for i in range(1, len(df_daily) + 1):
        slot_1.plotly_chart(build_savings_chart(df_daily.iloc[:i]), use_container_width=True)
        j = min(int(round(i * len(active_erlang) / len(df_daily))), len(active_erlang))
        slot_2.plotly_chart(build_wq_chart(active_erlang.iloc[:j]), use_container_width=True)
        time.sleep(0.45)
else:
    slot_1.plotly_chart(build_savings_chart(df_daily), use_container_width=True)
    slot_2.plotly_chart(build_wq_chart(active_erlang), use_container_width=True)

st.subheader("Daily Shift Plan (Baseline 45%)")
st.dataframe(df_daily, use_container_width=True, hide_index=True)

st.subheader(f"Erlang C Results ({counter_use}% Counter Use)")
st.dataframe(df_erlang.drop(columns=["Wq_num", "Base_Wq"]), use_container_width=True, hide_index=True)


st.subheader("Erlang C (M/M/c) Queueing Results by Shift Group")
st.dataframe(df_erlang, use_container_width=True, hide_index=True)

