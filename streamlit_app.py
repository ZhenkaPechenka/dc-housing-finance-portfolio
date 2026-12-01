"""DC Housing Finance Agency portfolio explorer (Streamlit).

Run locally:  streamlit run streamlit_app.py
Reads only committed files: data/processed/hfa_portfolio_clean.csv and the simplified
2022 ward boundaries in data/reference/, so it works on Streamlit Community Cloud.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed" / "hfa_portfolio_clean.csv"
WARDS = ROOT / "data" / "reference" / "dc_wards_2022.geojson"
AS_OF = pd.Timestamp("2026-11-16")  # same analysis date as the notebook

RED, ORANGE, PLUM, AMBER, RUST, GREY = "#E10600", "#FF7F11", "#B8327A", "#D99A00", "#A4471B", "#9C8A80"
STATUS_COLORS = {"Active": RED, "Under Construction": ORANGE, "Redeemed": PLUM, "Unknown": GREY}
STRATEGY_COLORS = {"New Construction": RED, "Preservation (Acq/Rehab)": ORANGE,
                   "Hybrid (Rehab + New)": PLUM, "Unknown": GREY}

st.set_page_config(page_title="DC housing finance portfolio", layout="wide")


@st.cache_data
def load() -> pd.DataFrame:
    df = pd.read_csv(DATA)
    for c in ("loan_closing_date", "compliance_end_date", "maturity_date"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df["ward"] = pd.to_numeric(df["ward"], errors="coerce").astype("Int64")
    df["ward_label"] = "Ward " + df["ward"].astype("string")
    return df


@st.cache_data
def wards() -> dict:
    g = json.loads(WARDS.read_text(encoding="utf-8"))
    for f in g["features"]:
        f["id"] = int(f["properties"]["WARD"])
    return g


def money(x: float) -> str:
    if pd.isna(x):
        return "n/a"
    return f"${x / 1e9:,.2f}B" if abs(x) >= 1e9 else f"${x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"${x:,.0f}"


df_all = load()

# ---------------------------------------------------------------- filters
st.sidebar.header("Filters")
ward_opts = sorted(int(w) for w in df_all["ward"].dropna().unique())
sel_wards = st.sidebar.multiselect("Ward", ward_opts, default=ward_opts, format_func=lambda w: f"Ward {w}")
sel_status = st.sidebar.multiselect("Loan status", list(STATUS_COLORS), default=list(STATUS_COLORS))
sel_strategy = st.sidebar.multiselect("Construction strategy", list(STRATEGY_COLORS), default=list(STRATEGY_COLORS))
groups = sorted(df_all["occupancy_group"].dropna().unique())
sel_group = st.sidebar.multiselect("Target population", groups, default=groups)
years = df_all["closing_year"].dropna()
y0, y1 = int(years.min()), int(years.max())
sel_years = st.sidebar.slider("Loan closing year", y0, y1, (y0, y1))
keep_undated = st.sidebar.checkbox("Include projects without a closing date", True)

mask = (df_all["ward"].isin(sel_wards) & df_all["loan_status"].isin(sel_status)
        & df_all["construction_group"].isin(sel_strategy) & df_all["occupancy_group"].isin(sel_group))
in_years = df_all["closing_year"].between(*sel_years)
mask &= in_years | (keep_undated & df_all["closing_year"].isna())
df = df_all[mask]

st.title("DC Housing Finance Agency portfolio")
st.caption("211 affordable-housing projects financed by the DC Housing Finance Agency, cleaned and de-duplicated "
           "(scattered-site loans split across buildings). Source: Open Data DC. Analysis date: 16 Nov 2026.")

if df.empty:
    st.warning("No projects match the filters. Widen the selection in the sidebar.")
    st.stop()

c = st.columns(5)
c[0].metric("Projects", f"{len(df):,}")
c[1].metric("Affordable units", f"{df['units_alloc'].sum():,.0f}")
c[2].metric("Original loan balance", money(df["loan_amount_alloc"].sum()))
c[3].metric("Median loan per unit", money(df["loan_per_unit"].median()))
expiring = df["compliance_end_date"].between(AS_OF, AS_OF + pd.DateOffset(years=5))
c[4].metric("Compliance ends in 5 y", help="Affordable units whose compliance period ends within 5 years", value=f"{df.loc[expiring, 'units_alloc'].sum():,.0f}")

tab_map, tab_wards, tab_time, tab_expiry, tab_data = st.tabs(
    ["Map", "Wards", "Over time", "Expiring affordability", "Data"])

# ---------------------------------------------------------------- map
with tab_map:
    by_ward = (df.groupby("ward")["loan_amount_alloc"].sum() / 1e6).reindex(range(1, 9), fill_value=0)
    fig = go.Figure()
    fig.add_trace(go.Choroplethmap(
        geojson=wards(), locations=by_ward.index, z=by_ward.values, featureidkey="id",
        colorscale=[[0, "#FFF1E6"], [0.5, "#FF9A4D"], [1, "#B30500"]], marker_opacity=0.45,
        marker_line_color="white", marker_line_width=1.5, colorbar=dict(title="Loans, $M", len=0.5, y=0.75),
        hovertemplate="Ward %{location}<br>Loans: $%{z:,.0f}M<extra></extra>"))
    pts = df.dropna(subset=["latitude", "longitude"])
    for status, color in STATUS_COLORS.items():
        d = pts[pts["loan_status"] == status]
        if d.empty:
            continue
        fig.add_trace(go.Scattermap(
            lat=d["latitude"], lon=d["longitude"], mode="markers", name=status,
            marker=dict(size=np.clip(np.sqrt(d["units"].fillna(50)) * 1.6, 6, 40), color=color, opacity=0.85),
            customdata=np.stack([d["project"], d["ward_label"], d["units"].fillna(0),
                                 d["loan_amount_alloc"].fillna(0) / 1e6, d["risk_share"], d["occupancy_group"]], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]:,.0f} units<br>"
                          "Loan: $%{customdata[3]:,.1f}M<br>%{customdata[4]} · %{customdata[5]}<extra></extra>"))
    fig.update_layout(map=dict(style="carto-positron", center=dict(lat=38.895, lon=-77.02), zoom=10.4),
                      height=620, margin=dict(l=0, r=0, t=0, b=0),
                      legend=dict(title="Loan status (size = units)", x=0.01, y=0.99, bgcolor="rgba(255,248,243,0.85)"))
    st.plotly_chart(fig, width="stretch")
    st.caption("Ward 3 has no DCHFA projects; Wards 7 and 8, east of the Anacostia, hold most of the portfolio.")

# ---------------------------------------------------------------- wards
with tab_wards:
    w = (df.groupby("ward").agg(projects=("project", "size"), units=("units_alloc", "sum"),
                                loans=("loan_amount_alloc", "sum"), median_loan_per_unit=("loan_per_unit", "median"))
         .reindex(range(1, 9), fill_value=0))
    w.index = [f"Ward {i}" for i in w.index]
    a, b = st.columns(2)
    fig = px.bar(w, x=w.index, y="loans", labels={"x": "", "loans": "Original loan balance ($)"},
                 color_discrete_sequence=[RED], title="Loan volume by ward")
    a.plotly_chart(fig, width="stretch")
    fig = px.bar(w, x=w.index, y="units", labels={"x": "", "units": "Affordable units"},
                 color_discrete_sequence=[ORANGE], title="Affordable units by ward")
    b.plotly_chart(fig, width="stretch")
    st.dataframe(w.style.format({"units": "{:,.0f}", "loans": "${:,.0f}", "median_loan_per_unit": "${:,.0f}"}),
                 width="stretch")

# ---------------------------------------------------------------- time
with tab_time:
    t = (df.dropna(subset=["closing_year"]).groupby(["closing_year", "construction_group"], as_index=False)
         .agg(units=("units_alloc", "sum"), loans=("loan_amount_alloc", "sum")))
    metric = st.radio("Show", ["units", "loans"], horizontal=True,
                      format_func=lambda m: "Affordable units" if m == "units" else "Loan volume ($)")
    fig = px.bar(t, x="closing_year", y=metric, color="construction_group", color_discrete_map=STRATEGY_COLORS,
                 labels={"closing_year": "Loan closing year", "units": "Affordable units", "loans": "Loan volume ($)",
                         "construction_group": "Strategy"})
    fig.update_layout(height=460, legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- expiry
with tab_expiry:
    e = df.dropna(subset=["compliance_end_date"]).copy()
    e["end_year"] = e["compliance_end_date"].dt.year
    e["state"] = np.where(e["compliance_end_date"] < AS_OF, "Already ended",
                          np.where(e["compliance_end_date"] <= AS_OF + pd.DateOffset(years=5), "Ends within 5 years",
                                   "Later"))
    agg = e.groupby(["end_year", "state"], as_index=False)["units_alloc"].sum()
    fig = px.bar(agg, x="end_year", y="units_alloc", color="state",
                 color_discrete_map={"Already ended": GREY, "Ends within 5 years": RED, "Later": AMBER},
                 labels={"end_year": "Compliance period end year", "units_alloc": "Units", "state": ""})
    fig.update_layout(height=420, legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")
    soon = e[e["state"] == "Ends within 5 years"].sort_values("compliance_end_date")
    st.subheader(f"{len(soon)} projects reach the end of their compliance period by {AS_OF.year + 5}")
    st.dataframe(soon[["project", "ward_label", "units", "loan_status", "compliance_end_date"]]
                 .rename(columns={"ward_label": "ward", "compliance_end_date": "compliance ends"}),
                 width="stretch", hide_index=True)

# ---------------------------------------------------------------- data
with tab_data:
    cols = ["project", "ward_label", "units", "loan_status", "risk_share", "construction_group", "height_category",
            "occupancy_group", "ami_levels", "loan_closing_date", "original_loan_balance", "loan_per_unit",
            "compliance_end_date"]
    st.dataframe(df[cols], width="stretch", hide_index=True)
    st.download_button("Download filtered table (CSV)", df[cols].to_csv(index=False).encode("utf-8"),
                       file_name="dchfa_portfolio_filtered.csv", mime="text/csv")
