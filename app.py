"""
==============================================================================
BIST ANALİZ TERMİNALİ (TradingView Benzeri Karanlık Tema) — app.py
==============================================================================
 
KURULUM ADIMLARI (Terminal / Komut İstemi üzerinden sırayla çalıştırın):
 
1. Python sürümünüzü kontrol edin (Python 3.9 veya üzeri önerilir):
       python --version
 
2. (İsteğe bağlı ama önerilen) Sanal ortam oluşturun ve aktif edin:
   - Windows:
       python -m venv venv
       venv\\Scripts\\activate
   - macOS / Linux:
       python3 -m venv venv
       source venv/bin/activate
 
3. Gerekli tüm kütüphaneleri tek komutla kurun:
       pip install streamlit yfinance plotly pandas numpy requests
 
4. Bu dosyayı "app.py" adıyla bir klasöre kaydedin.
 
5. Uygulamayı başlatın:
       streamlit run app.py
 
Tarayıcınız otomatik olarak http://localhost:8501 adresinde açılacaktır.
==============================================================================
"""
 
from __future__ import annotations
 
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
import streamlit as st
import yfinance as yf
 
 
# ----------------------------------------------------------------------------
# 1. SAYFA AYARLARI VE TRADINGVIEW KARANLIK TEMA STİLİ
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="BIST Terminali — Borsa İstanbul Analiz",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)
 
TRADINGVIEW_DARK_CSS = r"""
<style>
    /* Ana arka plan ve metin renkleri */
    .stApp {
        background-color: #131722;
        color: #d1d4dc;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
 
    /* Üst bar şeffaflığı ve padding ayarı */
    header[data-testid="stHeader"] {
        background-color: #131722;
        border-bottom: 1px solid #2a2e39;
    }
 
    /* Sol menü (sidebar) */
    section[data-testid="stSidebar"] {
        background-color: #181c27;
        border-right: 1px solid #2a2e39;
    }
    section[data-testid="stSidebar"] .stMarkdown h2,
    section[data-testid="stSidebar"] .stMarkdown h3 {
        color: #d1d4dc;
        font-size: 0.9rem;
        font-weight: 600;
        letter-spacing: 0.02em;
        margin-top: 0.75rem;
    }
 
    /* Girdi kutuları */
    .stTextInput input,
    .stSelectbox div[data-baseweb="select"] > div {
        background-color: #1e222d !important;
        color: #d1d4dc !important;
        border: 1px solid #2a2e39 !important;
        border-radius: 6px !important;
    }
    .stTextInput input:focus {
        border-color: #2962ff !important;
    }
 
    /* KPI Metrik kartları */
    div[data-testid="stMetric"] {
        background-color: #181c27;
        border: 1px solid #2a2e39;
        border-radius: 8px;
        padding: 12px 16px;
    }
    div[data-testid="stMetric"] label {
        color: #787b86 !important;
        font-size: 0.78rem !important;
    }
    div[data-testid="stMetricValue"] {
        color: #f0f3fa !important;
        font-variant-numeric: tabular-nums;
        font-size: 1.35rem !important;
    }
 
    /* Radio butonları (zaman aralığı) */
    div[data-testid="stRadio"] > div {
        gap: 6px;
    }
 
    /* Expander görünümü */
    .streamlit-expanderHeader {
        background-color: #181c27 !important;
        border: 1px solid #2a2e39 !important;
        color: #d1d4dc !important;
    }
 
    /* İnce ayırıcı çizgiler */
    hr {
        border-color: #2a2e39 !important;
        margin: 0.75rem 0 !important;
    }
 
    .block-container {
        padding-top: 1.25rem;
        padding-bottom: 1.5rem;
        max-width: 100%;
    }
</style>
"""
st.markdown(TRADINGVIEW_DARK_CSS, unsafe_allow_html=True)
 
 
# ----------------------------------------------------------------------------
# 2. SABİTLER: POPÜLER BIST HİSSELERİ VE ZAMAN ARALIKLARI
# ----------------------------------------------------------------------------
BIST_INDICES = ["XU100", "XU030"]
 
BIST30_LIST = [
    "AEFES",
    "AKBNK",
    "ASELS",
    "ASTOR",
    "BIMAS",
    "EKGYO",
    "ENKAI",
    "EREGL",
    "FROTO",
    "GARAN",
    "GUBRF",
    "ISCTR",
    "KCHOL",
    "KRDMD",
    "MGROS",
    "PETKM",
    "PGSUS",
    "SAHOL",
    "SASA",
    "SISE",
    "TAVHL",
    "TCELL",
    "THYAO",
    "TOASO",
    "TRALT",
    "TRMET",
    "TTKOM",
    "TUPRS",
    "VAKBN",
    "YKBNK",
]
 
POPULAR_BIST = BIST30_LIST + BIST_INDICES
 
# Yahoo Finance doğrudan "4h" aralığını desteklemediği için 4s mumları "1h" verisinden üretilir.
TIMEFRAME_CONFIG = {
    "15dk": {"interval": "15m", "period": "60d", "resample_rule": None},
    "1s": {"interval": "60m", "period": "6mo", "resample_rule": None},
    "4s": {"interval": "60m", "period": "1y", "resample_rule": "4h"},
    "1G": {"interval": "1d", "period": "2y", "resample_rule": None},
}
 
 
# ----------------------------------------------------------------------------
# 3. YARDIMCI FONKSİYONLAR: SEMBOL NORMALİZASYONU, VERİ ÇEKME VE İNDİKATÖRLER
# ----------------------------------------------------------------------------
def normalize_bist_symbol(raw_input: str) -> str:
    """Kullanıcı sadece 'THYAO' yazdığında otomatik olarak 'THYAO.IS' döndürür."""
    translation = str.maketrans("İŞĞÜÖÇışğüöç", "ISGUOCISGUOC")
    cleaned = raw_input.strip().translate(translation).upper().replace(" ", "")
    if not cleaned:
        return "THYAO.IS"
    if "." in cleaned or cleaned.startswith("^"):
        return cleaned
    return f"{cleaned}.IS"
 
 
def flatten_yf_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Yeni yfinance sürümlerinde dönen MultiIndex kolonları düzleştirir."""
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.get_level_values(0)
    return df
 
 
def resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """1 saatlik veriyi gerçek 4 saatlik OHLCV mumlarına dönüştürür."""
    agg = {
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum",
    }
    resampled = df.resample(rule, label="left", closed="left").agg(agg)
    return resampled.dropna(subset=["Open", "High", "Low", "Close"])
 
 
def calculate_ema(series: pd.Series, period: int) -> pd.Series:
    """Üstel Hareketli Ortalama (EMA) hesaplar."""
    return series.ewm(span=period, adjust=False).mean()
 
 
def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder yumuşatmalı RSI (14) hesaplar."""
    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
 
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
 
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    return rsi.fillna(100.0)
 
 
@st.cache_data(ttl=120, show_spinner=False)
def load_stock_data(symbol: str, timeframe_key: str) -> tuple[pd.DataFrame, dict]:
    """yfinance üzerinden BIST OHLCV verisini ve temel şirket bilgisini çeker."""
    cfg = TIMEFRAME_CONFIG[timeframe_key]
    df = yf.download(
        tickers=symbol,
        period=cfg["period"],
        interval=cfg["interval"],
        auto_adjust=False,
        progress=False,
    )
 
    if df is None or df.empty:
        return pd.DataFrame(), {}
 
    df = flatten_yf_columns(df)
    required_cols = ["Open", "High", "Low", "Close", "Volume"]
    df = df[[c for c in required_cols if c in df.columns]].copy()
    df.dropna(subset=["Open", "High", "Low", "Close"], inplace=True)
 
    # Zaman dilimini İstanbul saatine (UTC+3) çevir
    if df.index.tz is not None:
        df.index = df.index.tz_convert("Europe/Istanbul")
 
    if cfg["resample_rule"]:
        df = resample_ohlcv(df, cfg["resample_rule"])
 
    info: dict = {}
    try:
        ticker_obj = yf.Ticker(symbol)
        raw_info = ticker_obj.info or {}
        info = {
            "shortName": raw_info.get("longName") or raw_info.get("shortName") or symbol.replace(".IS", ""),
            "currency": raw_info.get("currency") or "TRY",
            "sector": raw_info.get("sector") or "Borsa İstanbul",
        }
    except Exception:
        info = {
            "shortName": symbol.replace(".IS", ""),
            "currency": "TRY",
            "sector": "Borsa İstanbul",
        }
 
    return df, info
 
 
TROY_OUNCE_GRAMS = 31.1034768
 
 
def fetch_bist30_futures_snapshot() -> dict | None:
    """TradingView futures tarayıcısından canlı BIST 30 Vadeli (XU030D1!) verisini çeker."""
    try:
        resp = requests.post(
            "https://scanner.tradingview.com/futures/scan",
            json={
                "symbols": {"tickers": ["BIST:XU030D1!"]},
                "columns": ["name", "close", "change", "change_abs"],
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=6,
        )
        data = resp.json().get("data", [])
        if data and data[0].get("d"):
            row = data[0]["d"]
            return {
                "Sembol": "XU030D1!",
                "Etiket": "BIST 30 Vadeli",
                "Fiyat": float(row[1]),
                "Değişim %": float(row[2] or 0.0),
                "Birim": "",
            }
    except Exception:
        pass
    return None
 
 
@st.cache_data(ttl=120, show_spinner=False)
def load_watchlist_snapshot() -> tuple[list[dict], list[dict], list[dict]]:
    """BIST 100/30, BIST 30 Vadeli, Altın/Gümüş Ons, Gram Altın TL ve tüm BIST 30 hisselerini çeker."""
    codes = BIST_INDICES + BIST30_LIST
    tickers = [f"{code}.IS" for code in codes]
    extra_tickers = ["GC=F", "SI=F", "TRY=X"]
    raw = yf.download(
        tickers=tickers + extra_tickers,
        period="5d",
        interval="1d",
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        threads=True,
    )
 
    indices_rows: list[dict] = []
    commodity_rows: list[dict] = []
    stock_rows: list[dict] = []
 
    if raw is None or raw.empty:
        return indices_rows, commodity_rows, stock_rows
 
    def extract_pair(tkr: str) -> tuple[float, float] | None:
        try:
            sub = raw[tkr] if isinstance(raw.columns, pd.MultiIndex) else raw
            closes = sub["Close"].dropna()
            if closes.empty:
                return None
            last_v = float(closes.iloc[-1])
            prev_v = float(closes.iloc[-2]) if len(closes) >= 2 else last_v
            return last_v, prev_v
        except Exception:
            return None
 
    for code, ticker in zip(codes, tickers):
        pair = extract_pair(ticker)
        if not pair:
            continue
        price, prev = pair
        pct = ((price - prev) / prev * 100.0) if prev else 0.0
        row = {"Sembol": code, "Fiyat": round(price, 2), "Değişim %": round(pct, 2)}
        if code in BIST_INDICES:
            row["Etiket"] = "BIST 100" if code == "XU100" else "BIST 30"
            row["Birim"] = ""
            indices_rows.append(row)
        else:
            stock_rows.append(row)
 
    viop = fetch_bist30_futures_snapshot()
    if viop:
        indices_rows.append(viop)
 
    gold_pair = extract_pair("GC=F")
    silver_pair = extract_pair("SI=F")
    fx_pair = extract_pair("TRY=X")
 
    if gold_pair and fx_pair:
        gram_now = (gold_pair[0] * fx_pair[0]) / TROY_OUNCE_GRAMS
        gram_prev = (gold_pair[1] * fx_pair[1]) / TROY_OUNCE_GRAMS
        gram_pct = ((gram_now - gram_prev) / gram_prev * 100.0) if gram_prev else 0.0
        commodity_rows.append({
            "Sembol": "GAUTRY",
            "Etiket": "Gram Altın TL",
            "Fiyat": round(gram_now, 2),
            "Değişim %": round(gram_pct, 2),
            "Birim": "₺",
        })
    if gold_pair:
        g_pct = ((gold_pair[0] - gold_pair[1]) / gold_pair[1] * 100.0) if gold_pair[1] else 0.0
        commodity_rows.append({
            "Sembol": "GC=F",
            "Etiket": "Altın Ons",
            "Fiyat": round(gold_pair[0], 2),
            "Değişim %": round(g_pct, 2),
            "Birim": "$",
        })
    if silver_pair:
        s_pct = ((silver_pair[0] - silver_pair[1]) / silver_pair[1] * 100.0) if silver_pair[1] else 0.0
        commodity_rows.append({
            "Sembol": "SI=F",
            "Etiket": "Gümüş Ons",
            "Fiyat": round(silver_pair[0], 2),
            "Değişim %": round(s_pct, 2),
            "Birim": "$",
        })
 
    return indices_rows, commodity_rows, stock_rows
 
 
# ----------------------------------------------------------------------------
# 4. SOL MENÜ (SIDEBAR)
# ----------------------------------------------------------------------------
if "selected_code" not in st.session_state:
    st.session_state["selected_code"] = "THYAO"
 
with st.sidebar:
    st.markdown("## BIST Terminali")
    st.caption("Yahoo Finance verisi · Otomatik .IS desteği")
    st.divider()
 
    st.markdown("### Hisse Seçimi")
    default_idx = (
        POPULAR_BIST.index(st.session_state["selected_code"])
        if st.session_state["selected_code"] in POPULAR_BIST
        else 0
    )
    quick_pick = st.selectbox(
        "BIST 30 / Endeks Seçimi",
        options=POPULAR_BIST,
        index=default_idx,
        help="Listeden seçin veya aşağıdaki kutuya doğrudan hisse kodu yazın.",
    )
    custom_ticker = st.text_input(
        "Özel Hisse Kodu Ara (ör: THYAO)",
        value="",
        placeholder="Örn: ASELS, PGSUS, SASA",
        help="Sadece THYAO yazmanız yeterlidir; arka planda otomatik THYAO.IS aranır.",
    )
 
    active_raw = custom_ticker.strip() if custom_ticker.strip() else quick_pick
    st.session_state["selected_code"] = active_raw.upper().replace(".IS", "")
    symbol = normalize_bist_symbol(active_raw)
    st.caption(f"Aktif sembol: **`{symbol}`**")
 
    st.divider()
    st.markdown("### Zaman Aralığı")
    timeframe = st.radio(
        "Mum periyodu",
        options=list(TIMEFRAME_CONFIG.keys()),
        index=3,  # Varsayılan: 1G
        horizontal=True,
        label_visibility="collapsed",
    )
 
    st.divider()
    st.markdown("### İndikatörler")
    show_ema20 = st.checkbox("EMA 20 (Üstel H.O. — Kehribar)", value=True)
    show_ema50 = st.checkbox("EMA 50 (Üstel H.O. — Mor)", value=True)
    show_rsi = st.checkbox("RSI (14) (Göreceli Güç Endeksi)", value=True)
    show_volume = st.checkbox("Hacim Çubukları", value=True)
 
    st.divider()
    if st.button("Verileri Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
 
 
# ----------------------------------------------------------------------------
# 5. VERİ YÜKLEME VE İNDİKATÖR HESAPLAMALARI
# ----------------------------------------------------------------------------
with st.spinner(f"{symbol} ({timeframe}) verileri yükleniyor..."):
    df, stock_info = load_stock_data(symbol, timeframe)
 
if df.empty:
    st.error(
        f"**{symbol}** için veri bulunamadı. Lütfen geçerli bir Borsa İstanbul "
        "hisse kodu girin (örnek: THYAO, GARAN, ASELS, XU100) ve internet bağlantınızı kontrol edin."
    )
    st.stop()
 
if show_ema20:
    df["EMA20"] = calculate_ema(df["Close"], 20)
if show_ema50:
    df["EMA50"] = calculate_ema(df["Close"], 50)
if show_rsi:
    df["RSI14"] = calculate_rsi(df["Close"], 14)
 
last_row = df.iloc[-1]
prev_row = df.iloc[-2] if len(df) > 1 else last_row
last_price = float(last_row["Close"])
prev_price = float(prev_row["Close"])
price_change = last_price - prev_price
pct_change = (price_change / prev_price * 100.0) if prev_price else 0.0
currency = stock_info.get("currency", "TRY")
 
 
# ----------------------------------------------------------------------------
# 6. ÜST ÖZET BAŞLIK VE KPI ŞERİDİ
# ----------------------------------------------------------------------------
col_chart, col_watch = st.columns([3.2, 1.15], gap="medium")
 
with col_chart:
    title_col, info_col = st.columns([3, 2])
    with title_col:
        st.markdown(
            f"<h2 style='margin:0;color:#f0f3fa;'>{symbol} · "
            f"<span style='font-weight:400;font-size:1.15rem;color:#9ea4b3;'>"
            f"{stock_info.get('shortName', '')}</span></h2>",
            unsafe_allow_html=True,
        )
    with info_col:
        st.markdown(
            f"<p style='text-align:right;color:#787b86;margin-top:0.5rem;font-size:0.85rem;'>"
            f"{timeframe} mumları · Toplam {len(df)} bar · {stock_info.get('sector', 'BIST')}</p>",
            unsafe_allow_html=True,
        )
 
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Son Fiyat", f"{last_price:,.2f} {currency}", f"{price_change:+.2f} ({pct_change:+.2f}%)")
    m2.metric("Bar Yüksek / Düşük", f"{float(last_row['High']):,.2f}", f"Düşük: {float(last_row['Low']):,.2f}", delta_color="off")
    m3.metric("Hacim", f"{int(last_row['Volume']):,}".replace(",", "."))
    m4.metric("EMA 20", f"{float(last_row['EMA20']):,.2f}" if show_ema20 else "Kapalı")
    m5.metric("RSI (14)", f"{float(last_row['RSI14']):.1f}" if show_rsi else "Kapalı")
 
 
    # ------------------------------------------------------------------------
    # 7. ETKİLEŞİMLİ PLOTLY MUM GRAFİĞİ (TRADINGVIEW KARANLIK TEMA)
    # ------------------------------------------------------------------------
    rows = 1 + (1 if show_volume else 0) + (1 if show_rsi else 0)
    if rows == 3:
        row_heights = [0.60, 0.16, 0.24]
    elif rows == 2 and show_rsi:
        row_heights = [0.72, 0.28]
    elif rows == 2 and show_volume:
        row_heights = [0.78, 0.22]
    else:
        row_heights = [1.0]
 
    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=row_heights,
    )
 
    # Tarih eksenini intraday boşluklardan arındırmak için string kategori ekseni kullan
    if timeframe == "1G":
        x_labels = df.index.strftime("%Y-%m-%d")
    else:
        x_labels = df.index.strftime("%d.%m %H:%M")
 
    # Ana Mum Grafik (Candlestick)
    fig.add_trace(
        go.Candlestick(
            x=x_labels,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            name=symbol,
            increasing=dict(line=dict(color="#26a69a", width=1), fillcolor="#26a69a"),
            decreasing=dict(line=dict(color="#ef5350", width=1), fillcolor="#ef5350"),
        ),
        row=1,
        col=1,
    )
 
    # EMA 20
    if show_ema20 and "EMA20" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=df["EMA20"],
                mode="lines",
                name="EMA 20",
                line=dict(color="#f59e0b", width=1.6),
                hovertemplate="EMA 20: %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=1,
        )
 
    # EMA 50
    if show_ema50 and "EMA50" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=df["EMA50"],
                mode="lines",
                name="EMA 50",
                line=dict(color="#a78bfa", width=1.6),
                hovertemplate="EMA 50: %{y:.2f}<extra></extra>",
            ),
            row=1,
            col=1,
        )
 
    current_row = 2
 
    # Hacim (Volume) alt paneli
    if show_volume:
        vol_colors = [
            "rgba(38, 166, 154, 0.55)" if c >= o else "rgba(239, 83, 80, 0.55)"
            for o, c in zip(df["Open"], df["Close"])
        ]
        fig.add_trace(
            go.Bar(
                x=x_labels,
                y=df["Volume"],
                name="Hacim",
                marker_color=vol_colors,
                hovertemplate="Hacim: %{y:,.0f}<extra></extra>",
            ),
            row=current_row,
            col=1,
        )
        fig.update_yaxes(title_text="Hacim", row=current_row, col=1, side="right")
        current_row += 1
 
    # RSI (14) alt paneli
    if show_rsi and "RSI14" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=df["RSI14"],
                mode="lines",
                name="RSI (14)",
                line=dict(color="#38bdf8", width=1.6),
                hovertemplate="RSI (14): %{y:.1f}<extra></extra>",
            ),
            row=current_row,
            col=1,
        )
        # 70 / 30 aşırı alım ve aşırı satım referans çizgileri
        fig.add_hline(y=70, line_dash="dash", line_color="rgba(239, 83, 80, 0.65)", line_width=1, row=current_row, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="rgba(38, 166, 154, 0.65)", line_width=1, row=current_row, col=1)
        fig.add_hline(y=50, line_dash="dot", line_color="rgba(120, 123, 134, 0.35)", line_width=1, row=current_row, col=1)
        fig.update_yaxes(
            title_text="RSI (14)",
            range=[0, 100],
            tickvals=[30, 50, 70],
            side="right",
            row=current_row,
            col=1,
        )
 
    # Son 120 mumu odakla (yakınlaştırma ve kaydırma açık)
    visible_bars = min(len(x_labels), 120)
    fig.update_layout(
        height=720 if rows == 3 else 620,
        paper_bgcolor="#131722",
        plot_bgcolor="#131722",
        font=dict(color="#d1d4dc", size=12),
        margin=dict(l=12, r=60, t=28, b=28),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            bgcolor="rgba(19, 23, 34, 0.7)",
        ),
        hovermode="x unified",
        dragmode="pan",
        xaxis_rangeslider_visible=False,
        xaxis=dict(range=[len(x_labels) - visible_bars - 1, len(x_labels) + 2]),
    )
 
    # Tüm eksen ızgaralarını TradingView tonlarında ayarla
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#1e222d",
        linecolor="#2a2e39",
        nticks=10,
        showspikes=True,
        spikecolor="#787b86",
        spikethickness=1,
        spikemode="across",
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#1e222d",
        linecolor="#2a2e39",
        side="right",
        showspikes=True,
        spikecolor="#787b86",
        spikethickness=1,
    )
 
    st.plotly_chart(
        fig,
        use_container_width=True,
        config={
            "scrollZoom": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
        },
    )
 
    # ------------------------------------------------------------------------
    # 8. HAM VERİ TABLOSU (İSTEĞE BAĞLI İNCELEME)
    # ------------------------------------------------------------------------
    with st.expander("Son 20 mum verisini tablo olarak görüntüle", expanded=False):
        display_df = df.tail(20).iloc[::-1].copy()
        display_df.index = display_df.index.strftime("%Y-%m-%d %H:%M" if timeframe != "1G" else "%Y-%m-%d")
        st.dataframe(display_df.round(2), use_container_width=True)
 
 
# ----------------------------------------------------------------------------
# 9. SAĞ İZLEME LİSTESİ: BIST 100 / BIST 30 ENDEKSLERİ VE TÜM BIST 30 HİSSELERİ
# ----------------------------------------------------------------------------
with col_watch:
    st.markdown("### İzleme Listesi")
    with st.spinner("Endeksler, emtialar ve BIST 30 verileri alınıyor..."):
        idx_rows, commodity_rows, stock_rows = load_watchlist_snapshot()
 
    summary_cards = idx_rows + commodity_rows
    if summary_cards:
        st.caption("Endeksler ve Emtialar")
        for i in range(0, len(summary_cards), 2):
            cols = st.columns(2)
            for j, row in enumerate(summary_cards[i : i + 2]):
                prefix = "$" if row["Birim"] == "$" else ""
                suffix = " ₺" if row["Birim"] == "₺" else ""
                with cols[j]:
                    st.metric(
                        row["Etiket"],
                        f"{prefix}{row['Fiyat']:,.2f}{suffix}",
                        f"{row['Değişim %']:+.2f}%",
                    )
 
    st.divider()
    st.caption(f"BIST 30 Hisseleri ({len(stock_rows)} adet)")
    watch_filter = st.text_input(
        "İzleme listesinde ara",
        value="",
        placeholder="Filtrele (ör: AKBNK)",
        label_visibility="collapsed",
    ).strip().upper()
 
    if stock_rows:
        filtered = [r for r in stock_rows if not watch_filter or watch_filter in r["Sembol"]]
        watch_df = pd.DataFrame(filtered)
        st.dataframe(
            watch_df,
            hide_index=True,
            use_container_width=True,
            height=540,
            column_config={
                "Sembol": st.column_config.TextColumn("Sembol", width="small"),
                "Fiyat": st.column_config.NumberColumn("Fiyat", format="%.2f"),
                "Değişim %": st.column_config.NumberColumn("Değişim %", format="%+.2f%%"),
            },
        )
    else:
        st.info("İzleme listesi verileri şu an yüklenemedi.")
