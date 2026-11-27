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

# --- Playbook Macro Anchors (Level-Based Regime Boundaries) ---
MACRO_ANCHORS = [
    {
        "Label": "US Dollar (DXY)",
        "Ticker": "DX-Y.NYB",
        "low_max": 100.0,
        "high_min": 105.0,
        "pivot": "103.5",
        "band_text": "Low <100.0 | Neutral 100.0–104.0 | High >105.0",
        "fmt": "{:.2f}",
    },
    {
        "Label": "US 10Y Yield",
        "Ticker": "^TNX",
        "low_max": 3.75,
        "high_min": 4.30,
        "pivot": "4.25%",
        "band_text": "Low <3.75% | Neutral 3.75–4.25% | High >4.30%",
        "fmt": "{:.2f}%",
    },
    {
        "Label": "Crude Oil (WTI)",
        "Ticker": "CL=F",
        "low_max": 65.0,
        "high_min": 80.0,
        "pivot": "$80.00",
        "band_text": "Low <$65 | Neutral $65–$80 | High >$80",
        "fmt": "${:.2f}",
    },
    {
        "Label": "VIX Volatility",
        "Ticker": "^VIX",
        "low_max": 12.0,
        "high_min": 22.0,
        "pivot": "18.0–20.0",
        "band_text": "Low <12.0 | Neutral 12.0–18.0 | High >22.0",
        "fmt": "{:.2f}",
    },
]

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


def classify_pct_regime(abs_pct: float, low_cut: float, high_cut: float) -> str:
    if pd.isna(abs_pct):
        return "N/A"
    if abs_pct < low_cut:
        return "LOW"
    if abs_pct <= high_cut:
        return "NEUTRAL"
    return "HIGH"


def classify_level_regime(val: float, low_max: float, high_min: float) -> str:
    if val is None or pd.isna(val):
        return "N/A"
    if val < low_max:
        return "LOW"
    if val > high_min:
        return "HIGH"
    return "NEUTRAL"


def regime_badge(regime: str) -> str:
    styles = {
        "LOW": ("#14532d", "#86efac", "#22c55e"),
        "NEUTRAL": ("#713f12", "#fde047", "#eab308"),
        "HIGH": ("#7f1d1d", "#fca5a5", "#ef4444"),
        "N/A": ("#1f2937", "#d1d5db", "#6b7280"),
    }
    bg, fg, border = styles.get(regime, styles["N/A"])
    return (
        f"<span style='background:{bg};color:{fg};border:1px solid {border};"
        f"padding:2px 8px;border-radius:999px;font-size:12px;font-weight:700;'>"
        f"{regime}</span>"
    )


def style_regime_cell(val: str) -> str:
    palette = {
        "LOW": "background-color: #14532d; color: #86efac; font-weight: 700;",
        "NEUTRAL": "background-color: #713f12; color: #fde047; font-weight: 700;",
        "HIGH": "background-color: #7f1d1d; color: #fca5a5; font-weight: 700;",
    }
    return palette.get(str(val), "color: #d1d5db;")


def style_change_cell(val) -> str:
    if val is None or pd.isna(val):
        return ""
    num = float(val)
    if num > 0:
        return "color: #4ade80; font-weight: 600;"
    if num < 0:
        return "color: #f87171; font-weight: 600;"
    return "color: #d1d5db;"


def render_styled_table(table_df: pd.DataFrame) -> None:
    styler = table_df.style
    if "Regime" in table_df.columns:
        styler = styler.map(style_regime_cell, subset=["Regime"])
    change_cols = [c for c in ["Change", "Change %"] if c in table_df.columns]
    if change_cols:
        styler = styler.map(style_change_cell, subset=change_cols)
    st.dataframe(styler, use_container_width=True, hide_index=True)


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
    only_high = st.toggle("Show only HIGH regime movers", value=False)
    if st.button("Refresh Market Data"):
        st.cache_data.clear()
        st.rerun()
    if st.button("Lock App"):
        st.session_state.authenticated = False
        st.rerun()

# --- Collect All Tickers & Fetch Snapshot ---
anchor_tickers = [a["Ticker"] for a in MACRO_ANCHORS]
sector_rows = []
for category, items in CATEGORIES.items():
    for name, ticker in items.items():
        sector_rows.append({"Category": category, "Asset": name, "Ticker": ticker})

universe_df = pd.DataFrame(sector_rows)
all_tickers = tuple(dict.fromkeys(anchor_tickers + universe_df["Ticker"].tolist()))
snapshot_df = load_market_snapshot(all_tickers)
snap_lookup = snapshot_df.set_index("Ticker").to_dict("index")

df = universe_df.merge(snapshot_df, on="Ticker", how="left")
df["Abs Change %"] = df["Change %"].abs()
df["Rule of Thumb"] = df["Category"].apply(
    lambda c: f"Low <{sector_rules[c]['low']:.2f}% | High >{sector_rules[c]['high']:.2f}%"
)
df["Regime"] = df.apply(
    lambda r: classify_pct_regime(
        r["Abs Change %"],
        sector_rules[r["Category"]]["low"],
        sector_rules[r["Category"]]["high"],
    ),
    axis=1,
)

# --- Header & Playbook Macro Strip ---
st.title("Macro & Commodity Monitoring Engine")
st.subheader("Macro Indicators (Playbook Boundaries)")

anchor_cols = st.columns(4)
anchor_regimes = []
for col, anchor in zip(anchor_cols, MACRO_ANCHORS):
    data = snap_lookup.get(anchor["Ticker"], {})
    last_val = data.get("Last")
    pct_val = data.get("Change %")
    reg = classify_level_regime(
        float(last_val) if last_val is not None and pd.notna(last_val) else None,
        anchor["low_max"],
        anchor["high_min"],
    )
    anchor_regimes.append(reg)

    val_str = anchor["fmt"].format(last_val) if last_val is not None and pd.notna(last_val) else "—"
    pct_str = f"{pct_val:+.2f}%" if pct_val is not None and pd.notna(pct_val) else "—"
    move_color = "#4ade80" if pct_val is not None and pd.notna(pct_val) and pct_val > 0 else ("#f87171" if pct_val is not None and pd.notna(pct_val) and pct_val < 0 else "inherit")

    with col:
        st.container(border=True).markdown(
            f"<div style='display:flex;justify-content:space-between;align-items:center;'>"
            f"<strong>{anchor['Label']}</strong>{regime_badge(reg)}</div>"
            f"<div style='font-size:24px;font-weight:700;margin:6px 0 2px 0;'>{val_str}</div>"
            f"<div style='font-size:13px;'>Move: <strong style='color:{move_color};'>{pct_str}</strong> &nbsp;|&nbsp; Pivot: <code>{anchor['pivot']}</code></div>"
            f"<div style='font-size:11px;opacity:0.75;margin-top:4px;'>{anchor['band_text']}</div>",
            unsafe_allow_html=True,
        )

# --- Overall Macro Regime & Sector Summary ---
sector_summary = []
for sector in CATEGORIES.keys():
    sub = df[df["Category"] == sector]
    avg_abs = float(sub["Abs Change %"].mean()) if sub["Abs Change %"].notna().any() else 0.0
    net_avg = float(sub["Change %"].mean()) if sub["Change %"].notna().any() else 0.0
    reg = classify_pct_regime(avg_abs, sector_rules[sector]["low"], sector_rules[sector]["high"])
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
high_sectors = summary_df[summary_df["Regime"] == "HIGH"]["Sector"].tolist()
low_sectors = summary_df[summary_df["Regime"] == "LOW"]["Sector"].tolist()

if len(high_sectors) >= 2:
    overall_macro = "HIGH VOLATILITY"
elif len(high_sectors) == 1 or len(low_sectors) < 3:
    overall_macro = "NEUTRAL / MIXED"
else:
    overall_macro = "LOW / CALM"

overall_avg_move = float(df["Abs Change %"].mean()) if df["Abs Change %"].notna().any() else 0.0
high_asset_count = int((df["Regime"] == "HIGH").sum())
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
    net_col = "#4ade80" if row["Net Bias %"] > 0 else ("#f87171" if row["Net Bias %"] < 0 else "inherit")
    with col:
        st.container(border=True).markdown(
            f"<div style='display:flex;justify-content:space-between;align-items:center;'>"
            f"<strong>{row['Sector']}</strong>{regime_badge(row['Regime'])}</div>"
            f"<div style='margin-top:6px;'>Avg |Move|: <strong>{row['Avg |Move| %']:.2f}%</strong> (Net: <code style='color:{net_col};'>{row['Net Bias %']:+.2f}%</code>)</div>"
            f"<div style='font-size:12px;opacity:0.75;margin-top:4px;'>{row['Rule']}</div>",
            unsafe_allow_html=True,
        )

st.divider()

# --- High-Regime Movers & Sector Tabs ---
high_df = df[df["Regime"] == "HIGH"]
if not high_df.empty:
    st.subheader("High-Regime Movers (Exceeding Sector Rule of Thumb)")
    render_styled_table(
        high_df[["Category", "Asset", "Ticker", "Last", "Change", "Change %", "Regime", "Rule of Thumb"]]
    )

tabs = st.tabs(["All Markets", "Energy", "Metals", "Agriculture", "Currencies"])

for tab, label in zip(tabs, ["All Markets", "Energy", "Metals", "Agriculture", "Currencies"]):
    with tab:
        view_df = df if label == "All Markets" else df[df["Category"] == label]
        if only_high:
            view_df = view_df[view_df["Regime"] == "HIGH"]
        render_styled_table(
            view_df[["Category", "Asset", "Ticker", "Last", "Prev Close", "Change", "Change %", "Regime", "Rule of Thumb"]]
        )
