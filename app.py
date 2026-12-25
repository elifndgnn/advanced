import math
import pandas as pd
import plotly.express as px
import streamlit as st

# Vardiya: (ad, başlangıç dk, bitiş dk, süre saat)
BLOCKS = [("Gece", 0, 330, 5.5), ("Sabah", 330, 510, 3.0),
          ("Gündüz", 510, 1020, 8.5), ("Akşam", 1020, 1440, 7.0)]
ARRIVALS = [(105, 0.25), (75, 0.50), (45, 0.25)]  # (kalkıştan kaç dk önce, pay)
DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def load_excel(file):
    flights = pd.read_excel(file, sheet_name="Sayfa9", usecols="A:E").dropna(subset=["Kalkış"])
    fleet = pd.read_excel(file, sheet_name="Sayfa8", usecols="F:H", skiprows=2, nrows=5)
    seats = (fleet["Yolcu Kapasitesi"] * fleet["Uçak Sayısı"]).sum() / fleet["Uçak Sayısı"].sum()
    return flights, seats


def hourly_demand(flights, pax):
    rows = []
    for date, dep in zip(flights["Tarih"], flights["Kalkış"]):
        for before, share in ARRIVALS:
            minute = dep.hour * 60 + dep.minute - before
            if minute < 0:  # gece yarısından önceye sarkan geliş
                date_a, minute = date - pd.Timedelta(days=1), minute + 1440
            else:
                date_a = date
            block = next(b[0] for b in BLOCKS if b[1] <= minute < b[2])
            rows.append((date_a, minute // 60, block, pax * share))
    d = pd.DataFrame(rows, columns=["date", "hour", "block", "pax"])
    d["lam"] = d.groupby(["date", "hour"])["pax"].transform("sum")
    return d


def erlang_c(lam, c, mu):
    """(rho, Pw, Lq, Wq dk) döndürür; kararsızsa Lq ve Wq NaN olur."""
    if lam <= 0:
        return 0.0, 0.0, 0.0, 0.0
    a = lam / mu
    if c <= a:
        return a / c if c else float("inf"), 1.0, math.nan, math.nan
    b = 1.0  # Erlang B özyinelemesi (büyük c için de güvenli)
    for n in range(1, c + 1):
        b = a * b / (n + a * b)
    rho = a / c
    pw = b / (1 - rho * (1 - b))
    lq = pw * rho / (1 - rho)
    return rho, pw, lq, 60 * lq / lam


def required_counters(lam, mu, target):
    """c_t: hedef bekleme süresini sağlayan en az kontuar."""
    if lam <= 0:
        return 0
    c = math.floor(lam / mu + 1e-9) + 1
    while erlang_c(lam, c, mu)[3] > target:
        c += 1
    return c


def build_plan(demand, mu, target=1.25):
    # 1) Her saat için gerekli kontuar (c_t)
    d = demand.copy()
    d["c_t"] = d["lam"].map(lambda lam: required_counters(lam, mu, target))
    # 2) Vardiya kontuarı: c_s = max(c_t)
    peaks = d.groupby(["date", "block"])[["c_t", "lam"]].max()
    rows = []
    for date in sorted(d["date"].unique()):
        for name, _, _, hours in BLOCKS:
            key = (date, name)
            c, lam = (int(peaks.at[key, "c_t"]), float(peaks.at[key, "lam"])) if key in peaks.index else (0, 0.0)
            rho, pw, lq, wq = erlang_c(lam, c, mu)
            rows.append({"Tarih": pd.Timestamp(date), "Gün": DAYS[pd.Timestamp(date).dayofweek],
                         "Vardiya": name, "λ": lam, "c": c, "ρ (%)": 100 * rho,
                         "Pw (%)": 100 * pw, "Lq": lq, "Wq (dk)": wq,
                         "Kontuar-saat": c * hours})
    return pd.DataFrame(rows)


def main():
    st.set_page_config(page_title="AJet ESB Check-in", layout="wide")
    st.title("AJet ESB Check-in Kapasite Modeli (M/M/c)")

    file = st.sidebar.file_uploader("Uçuş çalışma dosyası (.xlsx)", type="xlsx")
    if file is None:
        st.info("Başlamak için Excel dosyasını yükleyin.")
        return
    flights, seats = load_excel(file)

    s = st.sidebar
    load = s.number_input("Doluluk oranı (%)", 1.0, 100.0, 85.9) / 100
    use = s.number_input("Kontuar kullanım oranı (%)", 1, 100, 45) / 100
    service = s.number_input("Servis süresi (dk)", 0.5, 10.0, 1.8, 0.1)
    target = s.number_input("Hedef maks. Wq (dk)", 0.1, 15.0, 1.25, 0.05)
    available = s.number_input("Mevcut kontuar sayısı", 1, 100, 19)

    mu = 60 / service
    pax = round(seats * load * use)
    plan = build_plan(hourly_demand(flights, pax), mu, target)
    daily = plan.groupby(["Tarih", "Gün"], as_index=False)["Kontuar-saat"].sum()
    total = daily["Kontuar-saat"].sum()
    full = available * 24 * len(daily)
    operating = available * 18.5 * len(daily)

    k = st.columns(4)
    k[0].metric("Uçuş / yolcu (uçuş başı)", f"{len(flights)} / {pax}")
    k[1].metric("Haftalık kontuar-saat", f"{total:,.1f}")
    k[2].metric("Tasarruf (24 saat bazı)", f"%{100 * (1 - total / full):.1f}")
    k[3].metric("Tasarruf (05:30–24:00 bazı)", f"%{100 * (1 - total / operating):.1f}")

    if plan["c"].max() > available:
        st.error(f"{(plan['c'] > available).sum()} vardiya {available} kontuardan fazlasını gerektiriyor "
                 f"(en yüksek ihtiyaç: {plan['c'].max()}). Sonuçlar bu haliyle uygulanamaz.")

    st.subheader("Vardiya planı (açık kontuar)")
    table = plan.pivot(index=["Tarih", "Gün"], columns="Vardiya", values="c")[[b[0] for b in BLOCKS]]
    table["Kontuar-saat"] = daily["Kontuar-saat"].values
    table = table.reset_index()
    table["Tarih"] = table["Tarih"].dt.strftime("%d.%m.%Y")
    st.dataframe(table, hide_index=True, width="stretch")

    active = plan[plan["λ"] > 0]
    fig = px.bar(active, x="Gün", y="Wq (dk)", color="Vardiya", barmode="group",
                 category_orders={"Gün": DAYS}, title="Pik saatte ortalama bekleme")
    st.plotly_chart(fig, width="stretch")

    st.subheader("Kuyruk sonuçları")
    st.dataframe(active.assign(Tarih=active["Tarih"].dt.strftime("%d.%m.%Y")).round(2),
                 hide_index=True, width="stretch")
    st.download_button("Sonuçları CSV indir", plan.to_csv(index=False).encode("utf-8-sig"), "plan.csv")


if __name__ == "__main__":
    main()
