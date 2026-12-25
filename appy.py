import streamlit as st
import pandas as pd
import numpy as np
import math

st.set_page_config(page_title="AJet ESB Check-in Simulation", layout="wide")

def erlang_c_metrics(lam, mu, c):
    if lam <= 0 or c <= 0:
        return 0.0, 0.0, 0.0, 0.0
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

st.title("AJet Ankara Esenboğa (ESB) Check-in Capacity and Queueing Simulation")
st.markdown("Dec 21–27 Winter Schedule | **212 Domestic Flights** | Weighted Avg. Capacity: **197.69 seats**")

st.sidebar.header("Model Parameters")
avg_seats = st.sidebar.number_input("Average Aircraft Capacity (Seats)", value=197.69, step=1.0)
load_factor = st.sidebar.slider("Passenger Load Factor (%)", 50.0, 100.0, 85.9, 0.1) / 100.0
counter_ratio = st.sidebar.slider("Physical Counter Usage Rate (%)", 10.0, 100.0, 45.0, 1.0) / 100.0
service_time = st.sidebar.slider("Avg. Service Time E[S] (min/pax)", 1.0, 3.5, 1.8, 0.1)

st.sidebar.markdown("---")
st.sidebar.subheader("Shift Counter Plan")
c_night = st.sidebar.number_input("Night (00:00–05:30 | 5.5h)", min_value=0, max_value=30, value=0)
c_morning = st.sidebar.number_input("Morning Peak (05:30–08:30 | 3h)", min_value=1, max_value=30, value=19)
c_day = st.sidebar.number_input("Daytime & Noon (08:30–17:00 | 8.5h)", min_value=1, max_value=30, value=7)
c_evening = st.sidebar.number_input("Evening & Night (17:00–24:00 | 7h)", min_value=1, max_value=30, value=11)

mu = 60.0 / service_time
pax_per_flight = round(avg_seats * load_factor * counter_ratio)

st.sidebar.markdown("---")
uploaded_file = st.sidebar.file_uploader("Optional: Upload your Excel file (yolcuhiz)", type=["xlsx"])

hours = list(range(1, 24))
if uploaded_file is not None:
    df_yh = pd.read_excel(uploaded_file, sheet_name="yolcuhiz")
    selected_day = st.selectbox("Day to Simulate", ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"], index=4)
    hourly_lambda = df_yh[selected_day].values[:23]
else:
    st.info("You can upload your own Excel file (`yolcuhiz` sheet) from the left sidebar. Currently displaying a representative profile for Friday (peak day).")
    hourly_lambda = np.array([
        0, 0, 0, 0, 95, 570, 380, 190, 152, 190, 114, 152,
        190, 152, 190, 228, 304, 342, 266, 228, 190, 152, 76
    ])

rows = []
for h, lam in zip(hours, hourly_lambda):
    if 0 <= h <= 5:
        shift, c = "Night", c_night
    elif 6 <= h <= 8:
        shift, c = "Morning Peak", c_morning
    elif 9 <= h <= 16:
        shift, c = "Daytime & Noon", c_day
    else:
        shift, c = "Evening & Night", c_evening
        
    rho, pw, lq, wq = erlang_c_metrics(lam, mu, c)
    rows.append({
        "Hour": f"{h:02d}:00",
        "Shift": shift,
        "Passenger Arrival (λ)": lam,
        "Open Counters (c)": c,
        "Utilization (ρ %)": round(rho * 100, 1) if rho != float('inf') else 100.0,
        "Waiting Prob. (Pw %)": round(pw * 100, 1),
        "Avg. Queue Length (Lq)": round(lq, 2) if lq != float('inf') else "Unstable",
        "Avg. Wait Time (Wq, min)": round(wq, 2) if wq != float('inf') else "Unstable"
    })

df_res = pd.DataFrame(rows)

total_cs = (5.5 * c_night) + (3.0 * c_morning) + (8.5 * c_day) + (7.0 * c_evening)
baseline_cs = 24.0 * max(c_night, c_morning, c_day, c_evening)
savings_pct = ((baseline_cs - total_cs) / baseline_cs) * 100 if baseline_cs > 0 else 0

valid_wq = [r["Avg. Wait Time (Wq, min)"] for r in rows if isinstance(r["Avg. Wait Time (Wq, min)"], (int, float))]
max_wq = max(valid_wq) if valid_wq else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Counter Pax per Flight", f"{pax_per_flight} pax")
col2.metric("Service Rate (μ)", f"{mu:.2f} pax/hr")
col3.metric("Daily Counter-Hour Savings", f"{savings_pct:.1f}%", f"{total_cs:.1f} / {baseline_cs:.0f} hrs")
col4.metric("Max Avg. Wait Time (Wq)", f"{max_wq:.2f} min")

st.subheader("Hourly Passenger Demand and Counter Capacity")
chart_df = df_res.set_index("Hour")[["Passenger Arrival (λ)", "Utilization (ρ %)"]]
st.bar_chart(df_res.set_index("Hour")["Passenger Arrival (λ)"])

st.subheader("Hourly Erlang C (M/M/c) Performance Table")
st.dataframe(df_res, use_container_width=True)
