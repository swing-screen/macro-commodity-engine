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

# --- Asset Universe ---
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


# --- Header & Controls ---
st.title("Macro & Commodity Monitoring Engine")

with st.sidebar:
    st.header("Alert & Filter Settings")
    alert_threshold = st.slider(
        "Alert Threshold (|Change %|)",
        min_value=0.25,
        max_value=10.0,
        value=1.50,
        step=0.25,
    )
    only_alerts = st.toggle("Show only triggered alerts", value=False)
    if st.button("Refresh Market Data"):
        st.cache_data.clear()
        st.rerun()
    if st.button("Lock App"):
        st.session_state.authenticated = False
        st.rerun()

all_rows = []
for category, items in CATEGORIES.items():
    for name, ticker in items.items():
        all_rows.append({"Category": category, "Asset": name, "Ticker": ticker})

universe_df = pd.DataFrame(all_rows)
snapshot_df = load_market_snapshot(tuple(universe_df["Ticker"].unique()))
df = universe_df.merge(snapshot_df, on="Ticker", how="left")
df["Alert"] = df["Change %"].apply(
    lambda x: "🚨 TRIGGERED" if pd.notna(x) and abs(float(x)) >= alert_threshold else "—"
)

triggered_df = df[df["Alert"] == "🚨 TRIGGERED"]
st.metric("Triggered Alerts", len(triggered_df), delta=f"Threshold: ±{alert_threshold:.2f}%")

if not triggered_df.empty:
    st.subheader("Triggered Move Alerts")
    st.dataframe(
        triggered_df[["Category", "Asset", "Ticker", "Last", "Change", "Change %", "Alert"]],
        use_container_width=True,
        hide_index=True,
    )

tabs = st.tabs(["All Markets", "Energy", "Metals", "Agriculture", "Currencies"])

for tab, label in zip(tabs, ["All Markets", "Energy", "Metals", "Agriculture", "Currencies"]):
    with tab:
        view_df = df if label == "All Markets" else df[df["Category"] == label]
        if only_alerts:
            view_df = view_df[view_df["Alert"] == "🚨 TRIGGERED"]
        st.dataframe(
            view_df[["Category", "Asset", "Ticker", "Last", "Prev Close", "Change", "Change %", "Alert"]],
            use_container_width=True,
            hide_index=True,
        )
