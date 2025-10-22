from flask import Flask, render_template, request
import os
import requests
import yfinance as yf
import pandas as pd
from finta import TA
import plotly.graph_objects as go
import plotly.io as pio

app = Flask(__name__)

# --------------------------
# Interval restrictions (yfinance rules)
# --------------------------
VALID_COMBINATIONS = {
    "1m": "7d",     # max 7 days
    "2m": "60d",    # max 60 days
    "5m": "60d",
    "15m": "60d",
    "30m": "60d",
    "60m": "730d",  # ~2 years
    "90m": "60d",
    "1h": "730d",
    "1d": "max",
    "5d": "max",
    "1wk": "max",
    "1mo": "max",
    "3mo": "max"
}

# --------------------------
# Get Stock Data + Indicators
# --------------------------
def get_data(ticker, period="1y", interval="1d"):
    # Validate period vs interval
    max_allowed = VALID_COMBINATIONS.get(interval, "max")

    restricted = ["1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h"]
    if interval in restricted:
        period = max_allowed

    df = yf.download(ticker, period=period, interval=interval)
    if df is None or df.empty:
        return pd.DataFrame(), period

    df = df.reset_index()
    df.columns = [col[0].capitalize() if isinstance(col, tuple) else col.capitalize() for col in df.columns]

    # Indicators
    df['RSI'] = TA.RSI(df)
    df['EMA_9'] = TA.EMA(df, 9)
    df['EMA_15'] = TA.EMA(df, 15)

    macd = TA.MACD(df)
    df['MACD'] = macd['MACD']
    df['MACD_signal'] = macd['SIGNAL']

    bb = TA.BBANDS(df)
    df['BB_upper'] = bb['BB_UPPER']
    df['BB_lower'] = bb['BB_LOWER']

    # Extra indicators
    df['MOM'] = TA.MOM(df)
    df['STOCH_K'] = TA.STOCH(df)  # %K line
    df['STOCH_D'] = df['STOCH_K'].rolling(window=3).mean()  # %D = 3-period SMA of %K
    df['CCI'] = TA.CCI(df)
    df['ATR'] = TA.ATR(df)

    return df, period

# --------------------------
# Generate Trading Signals (10 signals + final summary)
# --------------------------
def generate_signals(df):
    df = df.dropna()
    if df.empty:
        return [], "HOLD", "⚪ FINAL CALL: HOLD"

    signals = []
    score = 0
    latest = df.iloc[-1]

    # 1. RSI
    if latest['RSI'] < 30:
        signals.append("🔼 RSI < 30 – Oversold (Buy Signal)")
        score += 1
    elif latest['RSI'] > 70:
        signals.append("🔽 RSI > 70 – Overbought (Sell Signal)")
        score -= 1
    else:
        signals.append("ℹ RSI Neutral")

    # 2. EMA crossover
    if len(df) >= 2:
        if df['EMA_9'].iloc[-2] < df['EMA_15'].iloc[-2] and latest['EMA_9'] > latest['EMA_15']:
            signals.append("🟢 EMA 9 crossed above EMA 15 – Bullish")
            score += 1
        elif df['EMA_9'].iloc[-2] > df['EMA_15'].iloc[-2] and latest['EMA_9'] < latest['EMA_15']:
            signals.append("🔴 EMA 9 crossed below EMA 15 – Bearish")
            score -= 1
        else:
            signals.append("ℹ No EMA crossover")

    # 3. MACD
    if latest['MACD'] > latest['MACD_signal']:
        signals.append("📈 MACD crossover – Bullish")
        score += 1
    elif latest['MACD'] < latest['MACD_signal']:
        signals.append("📉 MACD crossover – Bearish")
        score -= 1
    else:
        signals.append("ℹ MACD Neutral")

    # 4. Bollinger Bands
    if latest['Close'] > latest['BB_upper']:
        signals.append("⚠ Price broke above BB – Overbought (Sell)")
        score -= 1
    elif latest['Close'] < latest['BB_lower']:
        signals.append("⚠ Price broke below BB – Oversold (Buy)")
        score += 1
    else:
        signals.append("ℹ Price within Bollinger Bands")

    # 5. Price vs EMA 9
    if latest['Close'] > latest['EMA_9']:
        signals.append("✅ Close above EMA 9 – Bullish")
        score += 1
    else:
        signals.append("❌ Close below EMA 9 – Bearish")
        score -= 1

    # 6. Price vs EMA 15
    if latest['Close'] > latest['EMA_15']:
        signals.append("✅ Close above EMA 15 – Bullish")
        score += 1
    else:
        signals.append("❌ Close below EMA 15 – Bearish")
        score -= 1

    # 7. Momentum
    if latest['MOM'] > 0:
        signals.append("📊 Positive Momentum (Bullish)")
        score += 1
    else:
        signals.append("📊 Negative Momentum (Bearish)")
        score -= 1

    # 8. Stochastic
    if latest['STOCH_K'] > 80:
        signals.append("🔽 Stochastic Overbought (Sell)")
        score -= 1
    elif latest['STOCH_K'] < 20:
        signals.append("🔼 Stochastic Oversold (Buy)")
        score += 1
    else:
        signals.append("ℹ Stochastic Neutral")

    # 9. CCI
    if latest['CCI'] > 100:
        signals.append("📈 CCI above 100 – Bullish")
        score += 1
    elif latest['CCI'] < -100:
        signals.append("📉 CCI below -100 – Bearish")
        score -= 1
    else:
        signals.append("ℹ CCI Neutral")

    # 10. ATR
    if latest['ATR'] > df['ATR'].mean():
        signals.append("⚡ High volatility (ATR rising)")
    else:
        signals.append("💤 Low volatility (ATR stable)")

    # --------------------------
    # Final Decision
    # --------------------------
    if score >= 1:
        final_token = "BUY"
        final_text = f"🟢 FINAL CALL: BUY (Score: +{score})"
    elif score <= -1:
        final_token = "SELL"
        final_text = f"🔴 FINAL CALL: SELL (Score: {score})"
    else:
        final_token = "HOLD"
        final_text = f"⚪ FINAL CALL: HOLD (Score: {score})"

    return signals, final_token, final_text



# Plot Chart
# --------------------------
def plot_chart(df, ticker):
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=df['Date'], open=df['Open'], high=df['High'],
        low=df['Low'], close=df['Close'], name="Candlestick"
    ))
    fig.add_trace(go.Scatter(x=df['Date'], y=df['EMA_9'], line=dict(color='blue'), name="EMA 9"))
    fig.add_trace(go.Scatter(x=df['Date'], y=df['EMA_15'], line=dict(color='red'), name="EMA 15"))
    fig.add_trace(go.Scatter(x=df['Date'], y=df['BB_upper'], line=dict(color='green', dash='dot'), name="BB Upper"))
    fig.add_trace(go.Scatter(x=df['Date'], y=df['BB_lower'], line=dict(color='orange', dash='dot'), name="BB Lower"))

    fig.update_layout(title=f"{ticker} Technical Chart", xaxis_rangeslider_visible=False, template="plotly_dark")
    return pio.to_html(fig, full_html=False)

def _generate_chart_description(ticker, signals, period, interval):
    """Generate a short description for the current chart using OpenAI or Gemini if configured, else fallback."""
    provider = os.getenv("AI_PROVIDER", "").lower()
    api_key = os.getenv("AI_API_KEY", "")
    prompt = (
        f"Provide a concise, non-financial-advice description (<=100 words) of {ticker} technicals "
        f"for period={period} interval={interval}. Summarize sentiment from these signals: {', '.join(signals)}."
    )

    # Fallback heuristic if no provider configured
    if not provider or not api_key:
        bullish = sum(1 for s in signals if any(k in s.lower() for k in ["bullish", "oversold", "above"]))
        bearish = sum(1 for s in signals if any(k in s.lower() for k in ["bearish", "overbought", "below"]))
        tone = "slightly bullish" if bullish > bearish else ("slightly bearish" if bearish > bullish else "mixed")
        return f"Automated summary: Signals point to a {tone} setup on {ticker} for {period}/{interval}. Review trend, momentum, and volatility before making decisions."

    try:
        if provider == "openai":
            # OpenAI responses via HTTP (no extra dependency)
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                "messages": [
                    {"role": "system", "content": "You write short market chart descriptions. No financial advice."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": 120,
            }
            r = requests.post(url, headers=headers, json=payload, timeout=15)
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"].strip()
        elif provider == "gemini":
            # Google Gemini via Generative Language API
            model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            r = requests.post(url, json=payload, timeout=15)
            r.raise_for_status()
            data = r.json()
            return data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "") or \
                   "No description available."
        else:
            return _generate_chart_description.__doc__ or "AI provider not configured."
    except Exception:
        return "AI description unavailable at the moment."

# --------------------------
# Routes
# --------------------------
@app.route("/", methods=["GET", "POST"])
def index():
    chart_html = None
    chart_description = None
    error_message = None

    signals = []
    final_signal = ""
    final_text = ""
    ticker = ""
    period = "1y"
    interval = "1d"

    if request.method == "POST":
        try:
            ticker = request.form["ticker"].upper().strip()
            period = request.form["period"].strip()
            interval = request.form["interval"].strip()

            if not ticker:
                raise ValueError("Ticker is required")

            df, period = get_data(ticker, period, interval)
            if df is None or df.empty:
                # No red alert; still provide a neutral result
                signals, final_signal, final_text = generate_signals(df)
                chart_html = None
                chart_description = None
            else:
                signals, final_signal, final_text = generate_signals(df)
                chart_html = plot_chart(df, ticker)
                chart_description = _generate_chart_description(ticker, signals, period, interval)
        except Exception as e:
            error_message = f"Error: {str(e)}"

    return render_template(
        "index.html",
        chart_html=chart_html,
        chart_description=chart_description,
        error_message=error_message,
        signals=signals,
        final_signal=final_signal,
        final_text=final_text,
        ticker=ticker,
        period=period,
        interval=interval,
        active_page="dashboard",
    )
# Removed other routes - keeping only Dashboard

if __name__ == "__main__":
    app.run(debug=True)
