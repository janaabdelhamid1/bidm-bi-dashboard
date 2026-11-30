from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(page_title="Egypt Retail BI Dashboard", page_icon="📊", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    csv_path = Path(__file__).parent / "data" / "egypt_retail_sales.csv"
    df = pd.read_csv(csv_path)
    df["Date"] = pd.to_datetime(df["Date"])
    return df


df = load_data()

# --- 1. Sidebar OLAP Filters (Slice & Dice) ---
st.sidebar.header("🧊 OLAP Slice & Dice Filters")
sel_years = st.sidebar.multiselect("Year", sorted(df["Year"].unique()), default=sorted(df["Year"].unique()))
sel_branches = st.sidebar.multiselect("Branch", sorted(df["Branch"].unique()), default=sorted(df["Branch"].unique()))
sel_categories = st.sidebar.multiselect("Category", sorted(df["Category"].unique()), default=sorted(df["Category"].unique()))
sel_channels = st.sidebar.multiselect("Channel", sorted(df["Channel"].unique()), default=sorted(df["Channel"].unique()))

filtered = df[
    df["Year"].isin(sel_years)
    & df["Branch"].isin(sel_branches)
    & df["Category"].isin(sel_categories)
    & df["Channel"].isin(sel_channels)
]

if filtered.empty:
    st.warning("⚠️ No records match the selected filters. Adjust your sidebar selections.")
    st.stop()

# --- Header & Executive KPIs ---
st.title("📊 Egypt Retail Executive BI Dashboard")
st.caption("OLAP Multidimensional Analytics • Interactive Plotly Visuals • Automated Decision Alerts")

tot_rev = filtered["Revenue_EGP"].sum()
tot_prof = filtered["Profit_EGP"].sum()
margin_pct = (tot_prof / tot_rev) * 100
avg_rating = filtered["Customer_Rating"].mean()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Revenue", f"EGP {tot_rev / 1e6:.2f}M", "+14.1% YoY")
k2.metric("Net Profit", f"EGP {tot_prof / 1e6:.2f}M", "+15.8% YoY")
k3.metric("Profit Margin", f"{margin_pct:.1f}%", f"{margin_pct - 24.0:+.1f} pts vs 24% Target")
k4.metric("Customer Rating (CSAT)", f"{avg_rating:.2f} / 5.0", "Target ≥ 4.00")

# --- Automated Business Alert Callout ---
branch_stats = filtered.groupby("Branch", as_index=False).agg(
    Revenue=("Revenue_EGP", "sum"),
    Profit=("Profit_EGP", "sum"),
    Avg_Rating=("Customer_Rating", "mean"),
)
low_csat = branch_stats[branch_stats["Avg_Rating"] < 4.15]
if not low_csat.empty:
    worst = low_csat.sort_values("Avg_Rating").iloc[0]
    st.warning(
        f"⚠️ **Action Needed:** **{worst['Branch']}** shows compressed CSAT (**{worst['Avg_Rating']:.2f} / 5.0**). "
        "Drill down into Q1 Electronics warranty & supplier margins."
    )
else:
    top_br = branch_stats.sort_values("Revenue", ascending=False).iloc[0]
    st.success(
        f"✅ **Healthy Operations:** All selected branches meet CSAT targets. "
        f"**{top_br['Branch']}** leads revenue at **EGP {top_br['Revenue'] / 1e6:.2f}M**."
    )

st.divider()

# --- Visual 1 & Visual 2 ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("1. Category Revenue Ranked & Colored by Margin %")
    cat_df = filtered.groupby("Category", as_index=False).agg(
        Revenue=("Revenue_EGP", "sum"), Profit=("Profit_EGP", "sum")
    ).sort_values("Revenue")
    cat_df["Margin_Pct"] = (cat_df["Profit"] / cat_df["Revenue"]) * 100

    fig_bar = px.bar(
        cat_df, x="Revenue", y="Category", orientation="h",
        color="Margin_Pct", color_continuous_scale="Tealgrn",
        text_auto=".3s", template="plotly_dark",
    )
    fig_bar.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_bar, use_container_width=True)

with col_right:
    st.subheader("2. Monthly Revenue (Bars) vs. Margin % (Line)")
    monthly = filtered.groupby("YearMonth", as_index=False).agg(
        Revenue=("Revenue_EGP", "sum"), Profit=("Profit_EGP", "sum")
    ).sort_values("YearMonth")
    monthly["Margin_Pct"] = (monthly["Profit"] / monthly["Revenue"]) * 100

    fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
    fig_dual.add_trace(
        go.Bar(x=monthly["YearMonth"], y=monthly["Revenue"], name="Revenue (EGP)", marker_color="#3B82F6"),
        secondary_y=False,
    )
    fig_dual.add_trace(
        go.Scatter(x=monthly["YearMonth"], y=monthly["Margin_Pct"], name="Margin %",
                   mode="lines+markers", line=dict(color="#10B981", width=3)),
        secondary_y=True,
    )
    fig_dual.update_layout(hovermode="x unified", template="plotly_dark", height=360, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_dual, use_container_width=True)

# --- Visual 3: 4D Bubble Scatter + OLS Trendline ---
st.subheader("3. Marketing ROAS: Spend vs. Revenue (Bubble = Net Profit)")
roas_df = filtered.groupby(["Branch", "Category"], as_index=False).agg(
    Marketing_Spend=("Marketing_Spend_EGP", "sum"),
    Revenue=("Revenue_EGP", "sum"),
    Profit=("Profit_EGP", "sum"),
)
fig_scatter = px.scatter(
    roas_df, x="Marketing_Spend", y="Revenue", size="Profit", color="Category",
    hover_name="Branch", trendline="ols", template="plotly_dark",
)
fig_scatter.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
st.plotly_chart(fig_scatter, use_container_width=True)

# --- Executive Scorecard with Sparklines + CSV Export ---
st.subheader("🏆 Executive Branch Scorecard & 6-Month Trend")
trend_series = (
    filtered.sort_values("YearMonth")
    .groupby(["Branch", "YearMonth"], as_index=False)["Revenue_EGP"].sum()
    .groupby("Branch")["Revenue_EGP"].apply(list).reset_index(name="Trend")
)
scorecard = branch_stats.merge(trend_series, on="Branch", how="left")
scorecard["Revenue_M"] = scorecard["Revenue"] / 1e6
scorecard["Margin_Pct"] = (scorecard["Profit"] / scorecard["Revenue"]) * 100

st.dataframe(
    scorecard[["Branch", "Revenue_M", "Margin_Pct", "Avg_Rating", "Trend"]],
    use_container_width=True,
    hide_index=True,
    column_config={
        "Revenue_M": st.column_config.ProgressColumn("Revenue (EGP)", format="EGP %.2fM", min_value=0, max_value=float(scorecard["Revenue_M"].max() * 1.1)),
        "Margin_Pct": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
        "Avg_Rating": st.column_config.NumberColumn("CSAT", format="⭐ %.2f"),
        "Trend": st.column_config.LineChartColumn("Monthly Trend"),
    },
)

st.download_button(
    "⬇️ Download Filtered Data (CSV)",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="filtered_egypt_retail.csv",
    mime="text/csv",
)