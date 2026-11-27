import os
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Macro & Commodity Monitor",
    page_icon="📊",
    layout="wide",
)

# --- Passcode Gate ---
expected_passcode = None
try:
    expected_passcode = st.secrets.get("APP_PASSCODE")
except Exception:
    expected_passcode = None

if not expected_passcode:
    expected_passcode = os.environ.get("APP_PASSCODE")

if not expected_passcode:
    st.error("APP_PASSCODE is not configured in Streamlit Secrets.")
    st.info('Add `APP_PASSCODE = "your-passcode"` under App Settings → Secrets and save.')
    st.stop()

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.title("Restricted Access")
    st.caption("Enter your passcode to access the Macro & Commodity Monitoring Engine.")
    entered_code = st.text_input("Passcode", type="password")
    if st.button("Unlock", type="primary"):
        if entered_code == expected_passcode:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Invalid passcode.")
    st.stop()

# --- Asset Universe & Default Sector Rules of Thumb (Low / High |Change %|) ---
CATEGORIES = {
    "Energy": {
        "WTI Crude Oil": "CL=F",
        "Brent Crude Oil": "BZ=F",
        "Natural Gas": "NG=F",
        "RBOB Gasoline": "RB=F",
        "Heating Oil": "HO=F",
    },
    "Metals": {
        "Gold": "GC=F",
        "Silver": "SI=F",
        "Copper": "HG=F",
        "Platinum": "PL=F",
        "Palladium": "PA=F",
    },
    "Agriculture": {
        "Corn": "ZC=F",
        "Soybeans": "ZS=F",
        "Wheat": "ZW=F",
        "Coffee": "KC=F",
        "Sugar #11": "SB=F",
        "Cocoa": "CC=F",
    },
    "Currencies": {
        "US Dollar Index (DXY)": "DX-Y.NYB",
        "EUR/USD": "EURUSD=X",
        "USD/JPY": "JPY=X",
        "GBP/USD": "GBPUSD=X",
        "USD/CAD": "CAD=X",
        "USD/VND": "VND=X",
    },
}

DEFAULT_SECTOR_RULES = {
    "Energy": {"low": 1.00, "high": 2.50},
    "Metals": {"low": 0.75, "high": 1.75},
    "Agriculture": {"low": 0.75, "high": 1.50},
    "Currencies": {"low": 0.30, "high": 0.75},
}


def classify_regime(abs_pct: float, low_cut: float, high_cut: float) -> str:
    if pd.isna(abs_pct):
        return "N/A"
    if abs_pct < low_cut:
        return "🟢 LOW"
    if abs_pct <= high_cut:
        return "🟡 NEUTRAL"
    return "🔴 HIGH"


@st.cache_data(ttl=300)
def load_market_snapshot(tickers: tuple[str, ...]) -> pd.DataFrame:
    rows = []
    for ticker in tickers:
        try:
            hist = yf.Ticker(ticker).history(period="5d", interval="1d")
            closes = hist["Close"].dropna()
            if len(closes) >= 2:
                prev_close = float(closes.iloc[-2])
                last_price = float(closes.iloc[-1])
                chg = last_price - prev_close
                pct_chg = (chg / prev_close) * 100.0 if prev_close else 0.0
                rows.append(
                    {
                        "Ticker": ticker,
                        "Last": round(last_price, 4),
                        "Prev Close": round(prev_close, 4),
                        "Change": round(chg, 4),
                        "Change %": round(pct_chg, 2),
                    }
                )
            elif len(closes) == 1:
                last_price = float(closes.iloc[-1])
                rows.append(
                    {
                        "Ticker": ticker,
                        "Last": round(last_price, 4),
                        "Prev Close": None,
                        "Change": None,
                        "Change %": None,
                    }
                )
        except Exception:
            rows.append(
                {
                    "Ticker": ticker,
                    "Last": None,
                    "Prev Close": None,
                    "Change": None,
                    "Change %": None,
                }
            )
    return pd.DataFrame(rows)


# --- Sidebar Parameters ---
with st.sidebar:
    st.header("Macro Regime Parameters")
    st.caption("Rule-of-Thumb |Change %| bands per sector (Low / High):")
    sector_rules = {}
    for sector, defaults in DEFAULT_SECTOR_RULES.items():
        with st.expander(f"{sector} Bands", expanded=False):
            low_val = st.number_input(
                f"{sector} Low Cutoff (%)",
                min_value=0.05,
                max_value=10.0,
                value=defaults["low"],
                step=0.05,
                key=f"{sector}_low",
            )
            high_val = st.number_input(
                f"{sector} High Cutoff (%)",
                min_value=0.10,
                max_value=20.0,
                value=defaults["high"],
                step=0.10,
                key=f"{sector}_high",
            )
            sector_rules[sector] = {"low": low_val, "high": max(high_val, low_val + 0.05)}

    st.divider()
    only_high = st.toggle("Show only 🔴 HIGH regime movers", value=False)
    if st.button("Refresh Market Data"):
        st.cache_data.clear()
        st.rerun()
    if st.button("Lock App"):
        st.session_state.authenticated = False
        st.rerun()

# --- Load & Classify Data ---
all_rows = []
for category, items in CATEGORIES.items():
    for name, ticker in items.items():
        all_rows.append({"Category": category, "Asset": name, "Ticker": ticker})

universe_df = pd.DataFrame(all_rows)
snapshot_df = load_market_snapshot(tuple(universe_df["Ticker"].unique()))
df = universe_df.merge(snapshot_df, on="Ticker", how="left")

df["Abs Change %"] = df["Change %"].abs()
df["Rule of Thumb"] = df["Category"].apply(
    lambda c: f"<{sector_rules[c]['low']:.2f}% Low | >{sector_rules[c]['high']:.2f}% High"
)
df["Regime"] = df.apply(
    lambda r: classify_regime(
        r["Abs Change %"],
        sector_rules[r["Category"]]["low"],
        sector_rules[r["Category"]]["high"],
    ),
    axis=1,
)

# --- Top Macro Dashboard Parameter Bar ---
st.title("Macro & Commodity Monitoring Engine")

sector_summary = []
for sector in CATEGORIES.keys():
    sub = df[df["Category"] == sector]
    avg_abs = float(sub["Abs Change %"].mean()) if sub["Abs Change %"].notna().any() else 0.0
    net_avg = float(sub["Change %"].mean()) if sub["Change %"].notna().any() else 0.0
    reg = classify_regime(avg_abs, sector_rules[sector]["low"], sector_rules[sector]["high"])
    sector_summary.append(
        {
            "Sector": sector,
            "Avg |Move| %": round(avg_abs, 2),
            "Net Bias %": round(net_avg, 2),
            "Regime": reg,
            "Rule": f"Low < {sector_rules[sector]['low']:.2f}% | Neutral {sector_rules[sector]['low']:.2f}–{sector_rules[sector]['high']:.2f}% | High > {sector_rules[sector]['high']:.2f}%",
        }
    )

summary_df = pd.DataFrame(sector_summary)
high_sectors = summary_df[summary_df["Regime"] == "🔴 HIGH"]["Sector"].tolist()
low_sectors = summary_df[summary_df["Regime"] == "🟢 LOW"]["Sector"].tolist()

if len(high_sectors) >= 2:
    overall_macro = "🔴 HIGH VOLATILITY"
elif len(high_sectors) == 1 or len(low_sectors) < 3:
    overall_macro = "🟡 NEUTRAL / MIXED"
else:
    overall_macro = "🟢 LOW / CALM"

overall_avg_move = float(df["Abs Change %"].mean()) if df["Abs Change %"].notna().any() else 0.0
high_asset_count = int((df["Regime"] == "🔴 HIGH").sum())
top_sector_row = summary_df.sort_values("Avg |Move| %", ascending=False).iloc[0]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Overall Macro Regime", overall_macro)
m2.metric("Cross-Asset Avg |Move|", f"{overall_avg_move:.2f}%")
m3.metric(
    "Most Active Sector",
    top_sector_row["Sector"],
    delta=f"{top_sector_row['Avg |Move| %']:.2f}% avg move",
)
m4.metric("High-Regime Assets", f"{high_asset_count} / {len(df)}")

st.subheader("Sector Movement & Regime Rule of Thumb")
c1, c2, c3, c4 = st.columns(4)
for col, row in zip([c1, c2, c3, c4], sector_summary):
    with col:
        st.container(border=True).markdown(
            f"**{row['Sector']}** — {row['Regime']}\n\n"
            f"Avg |Move|: **{row['Avg |Move| %']:.2f}%** (Net: `{row['Net Bias %']:+.2f}%`)\n\n"
            f"Rule: `{row['Rule']}`"
        )

st.divider()

# --- High-Regime Movers & Sector Tabs ---
high_df = df[df["Regime"] == "🔴 HIGH"]
if not high_df.empty:
    st.subheader("High-Regime Movers (Exceeding Sector Rule of Thumb)")
    st.dataframe(
        high_df[["Category", "Asset", "Ticker", "Last", "Change", "Change %", "Regime", "Rule of Thumb"]],
        use_container_width=True,
        hide_index=True,
    )

tabs = st.tabs(["All Markets", "Energy", "Metals", "Agriculture", "Currencies"])

for tab, label in zip(tabs, ["All Markets", "Energy", "Metals", "Agriculture", "Currencies"]):
    with tab:
        view_df = df if label == "All Markets" else df[df["Category"] == label]
        if only_high:
            view_df = view_df[view_df["Regime"] == "🔴 HIGH"]
        st.dataframe(
            view_df[["Category", "Asset", "Ticker", "Last", "Prev Close", "Change", "Change %", "Regime", "Rule of Thumb"]],
            use_container_width=True,
            hide_index=True,
        )
