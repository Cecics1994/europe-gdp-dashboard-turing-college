"""Minimal dashboard of European countries' GDP, using World Bank open data."""

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(page_title="Europe GDP", page_icon="🇪🇺", layout="wide")

# ISO3 code -> display name for European countries (incl. microstates the WB covers).
COUNTRIES = {
    "ALB": "Albania", "AND": "Andorra", "AUT": "Austria", "BLR": "Belarus",
    "BEL": "Belgium", "BIH": "Bosnia & Herzegovina", "BGR": "Bulgaria",
    "HRV": "Croatia", "CYP": "Cyprus", "CZE": "Czechia", "DNK": "Denmark",
    "EST": "Estonia", "FIN": "Finland", "FRA": "France", "DEU": "Germany",
    "GRC": "Greece", "HUN": "Hungary", "ISL": "Iceland", "IRL": "Ireland",
    "ITA": "Italy", "XKX": "Kosovo", "LVA": "Latvia", "LIE": "Liechtenstein",
    "LTU": "Lithuania", "LUX": "Luxembourg", "MLT": "Malta", "MDA": "Moldova",
    "MCO": "Monaco", "MNE": "Montenegro", "NLD": "Netherlands",
    "MKD": "North Macedonia", "NOR": "Norway", "POL": "Poland",
    "PRT": "Portugal", "ROU": "Romania", "RUS": "Russia", "SMR": "San Marino",
    "SRB": "Serbia", "SVK": "Slovakia", "SVN": "Slovenia", "ESP": "Spain",
    "SWE": "Sweden", "CHE": "Switzerland", "TUR": "Türkiye", "UKR": "Ukraine",
    "GBR": "United Kingdom",
}

EU27 = {
    "AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU",
    "GRC", "HUN", "IRL", "ITA", "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT",
    "ROU", "SVK", "SVN", "ESP", "SWE",
}

INDICATORS = {
    "NY.GDP.MKTP.CD": "gdp",          # GDP, current US$
    "NY.GDP.PCAP.CD": "gdp_pc",       # GDP per capita, current US$
    "NY.GDP.MKTP.KD.ZG": "growth",    # GDP growth, annual %
    "SP.POP.TOTL": "population",
}

ACCENT = "#2563eb"
MUTED = "#9ca3af"


@st.cache_data(ttl=24 * 3600, show_spinner="Loading World Bank data…")
def load_data(start: int = 2000, end: int = 2025) -> pd.DataFrame:
    codes = ";".join(COUNTRIES)
    frames = []
    for indicator, col in INDICATORS.items():
        url = (
            f"https://api.worldbank.org/v2/country/{codes}/indicator/{indicator}"
            f"?format=json&date={start}:{end}&per_page=20000"
        )
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        if len(payload) < 2 or payload[1] is None:
            raise RuntimeError(f"No data returned for {indicator}")
        rows = [
            {"iso3": r["countryiso3code"], "year": int(r["date"]), col: r["value"]}
            for r in payload[1]
        ]
        frames.append(pd.DataFrame(rows).set_index(["iso3", "year"]))
    df = pd.concat(frames, axis=1).reset_index()
    df["country"] = df["iso3"].map(COUNTRIES)
    df["eu"] = df["iso3"].isin(EU27)
    return df.dropna(subset=["country"])


def fmt_usd(value: float) -> str:
    for div, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(value) >= div:
            return f"${value / div:,.2f}{suffix}"
    return f"${value:,.0f}"


def style(fig, height=380):
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=12, color="#374151"),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="#e5e7eb", zeroline=False)
    return fig


# ---------------------------------------------------------------- data
try:
    data = load_data()
except Exception as exc:  # network / API problems
    st.error(f"Could not load data from the World Bank API: {exc}")
    st.stop()

gdp_years = sorted(data.loc[data["gdp"].notna(), "year"].unique())
# Latest year with good coverage (some countries report late).
coverage = data[data["gdp"].notna()].groupby("year")["iso3"].nunique()
default_year = int(coverage[coverage >= 0.8 * len(COUNTRIES)].index.max())

# ---------------------------------------------------------------- header
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1300px;}
      [data-testid="stMetric"] {
        background: white; border: 1px solid #eceef1; border-radius: 12px;
        padding: 16px 20px;
      }
      [data-testid="stMetricLabel"] p {color: #6b7280; font-size: 0.85rem;}
      h1 {font-weight: 650; letter-spacing: -0.02em;}
    </style>
    """,
    unsafe_allow_html=True,
)

head_l, head_r = st.columns([3, 2], vertical_alignment="bottom")
with head_l:
    st.title("Europe GDP")
    st.caption("Nominal GDP in current US$ · Source: World Bank Open Data")
with head_r:
    c1, c2 = st.columns(2)
    year = c1.selectbox(
        "Year", gdp_years[::-1], index=gdp_years[::-1].index(default_year)
    )
    scope = c2.segmented_control(
        "Scope", ["All Europe", "EU-27"], default="All Europe"
    ) or "All Europe"

df = data if scope == "All Europe" else data[data["eu"]]
cur = df[df["year"] == year].dropna(subset=["gdp"])
prev = df[df["year"] == year - 1].dropna(subset=["gdp"])

# ---------------------------------------------------------------- KPIs
total = cur["gdp"].sum()
prev_total = prev[prev["iso3"].isin(cur["iso3"])]["gdp"].sum()
pop = cur["population"].sum()
top = cur.nlargest(1, "gdp").iloc[0]
growth = cur.dropna(subset=["growth"])
weighted_growth = (growth["growth"] * growth["gdp"]).sum() / growth["gdp"].sum()
fastest = growth.nlargest(1, "growth").iloc[0]

k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Total GDP",
    fmt_usd(total),
    f"{(total / prev_total - 1) * 100:+.1f}% vs {year - 1}" if prev_total else None,
)
k2.metric("GDP per capita", fmt_usd(total / pop), f"{len(cur)} countries", delta_color="off")
k3.metric("Real growth (GDP-weighted)", f"{weighted_growth:.1f}%",
          f"Fastest: {fastest['country']} {fastest['growth']:+.1f}%", delta_color="off")
k4.metric("Largest economy", top["country"],
          f"{top['gdp'] / total * 100:.1f}% of total", delta_color="off")

st.write("")

# ---------------------------------------------------------------- map + ranking
left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader("GDP by country", divider="gray")
    metric_choice = st.radio(
        "Map metric", ["Total GDP", "GDP per capita", "Real growth"],
        horizontal=True, label_visibility="collapsed",
    )
    col = {"Total GDP": "gdp", "GDP per capita": "gdp_pc", "Real growth": "growth"}[metric_choice]
    fig = px.choropleth(
        cur, locations="iso3", color=col, hover_name="country",
        color_continuous_scale="RdBu" if col == "growth" else "Blues",
        color_continuous_midpoint=0 if col == "growth" else None,
        hover_data={"iso3": False, "gdp": ":$,.3s", "gdp_pc": ":$,.0f", "growth": ":.1f"},
        labels={"gdp": "GDP", "gdp_pc": "Per capita", "growth": "Growth %"},
    )
    fig.update_geos(
        scope="europe", projection_type="natural earth",
        showframe=False, showcoastlines=False, showland=True, landcolor="#f3f4f6",
        lataxis_range=[34, 71], lonaxis_range=[-25, 45], bgcolor="rgba(0,0,0,0)",
    )
    fig.update_coloraxes(colorbar=dict(title="", thickness=10, len=0.7))
    st.plotly_chart(style(fig, 470), width="stretch")

with right:
    st.subheader("Top 10 economies", divider="gray")
    top10 = cur.nlargest(10, "gdp").sort_values("gdp")
    fig = px.bar(top10, x="gdp", y="country", orientation="h", text="gdp")
    fig.update_traces(
        marker_color=[ACCENT if i == len(top10) - 1 else "#93c5fd" for i in range(len(top10))],
        texttemplate="%{text:$.3s}", textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:$,.3s}<extra></extra>",
    )
    fig = style(fig, 470)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- trend
st.subheader("GDP over time", divider="gray")
top5 = cur.nlargest(5, "gdp")["country"].tolist()
picked = st.multiselect(
    "Countries", sorted(df["country"].unique()), default=top5,
    label_visibility="collapsed", placeholder="Choose countries to compare",
)
if picked:
    trend = df[df["country"].isin(picked)].dropna(subset=["gdp"]).sort_values("year")
    fig = px.line(trend, x="year", y="gdp", color="country", markers=False,
                  color_discrete_sequence=px.colors.qualitative.Safe)
    fig.update_traces(line_width=2.2, hovertemplate="%{x}: %{y:$,.3s}<extra>%{fullData.name}</extra>")
    fig.add_vline(x=year, line_dash="dot", line_color=MUTED)
    fig = style(fig, 360)
    fig.update_layout(legend=dict(title=None, orientation="h", y=1.08, x=0))
    fig.update_yaxes(title=None, tickformat="$.2s")
    fig.update_xaxes(title=None)
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- table
st.subheader("All countries", divider="gray")
table = (
    cur.assign(share=cur["gdp"] / total * 100, gdp=cur["gdp"] / 1e9)
    .sort_values("gdp", ascending=False)
    [["country", "gdp", "share", "gdp_pc", "growth", "population"]]
)
st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    column_config={
        "country": "Country",
        "gdp": st.column_config.NumberColumn("GDP (US$ bn)", format="%.1f"),
        "share": st.column_config.ProgressColumn(
            "Share of total", format="%.1f%%", min_value=0, max_value=float(table["share"].max())
        ),
        "gdp_pc": st.column_config.NumberColumn("Per capita (US$)", format="dollar"),
        "growth": st.column_config.NumberColumn("Real growth", format="%.1f%%"),
        "population": st.column_config.NumberColumn("Population", format="compact"),
    },
)
