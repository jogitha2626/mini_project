from flask import Flask, render_template, request, redirect, url_for, session, flash
import requests
import pandas as pd
import yfinance as yf
from finta import TA
import plotly.graph_objects as go
import plotly.io as pio

app = Flask(__name__)
app.secret_key = "AIzaSyA-0sInmsLo0vCatagHYsJn3SN1cNkMS2g"

# ------------------------------
# Demo login users
# ------------------------------
DEMO_USERS = {
    "user1": "pass123",
    "data_analyst": "trendAI@456",
    "finance_guru": "alpha789",
    "trader_01": "chart@999",
    "guest": "guest@321",
}

# ------------------------------
# Valid intervals
# ------------------------------
VALID_COMBINATIONS = {
    "1m": "7d",
    "2m": "60d",
    "5m": "60d",
    "15m": "60d",
    "30m": "60d",
    "60m": "730d",
    "90m": "60d",
    "1h": "730d",
    "1d": "max",
    "5d": "max",
    "1wk": "max",
    "1mo": "max",
    "3mo": "max",
}


# ------------------------------
# Get Yahoo Finance Data
# ------------------------------
def get_data(ticker, period="1y", interval="1d"):
    max_allowed = VALID_COMBINATIONS.get(interval, "max")
    restricted = ["1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h"]
    if interval in restricted:
        period = max_allowed

    try:
        # Download data with proper parameters
        data = yf.download(ticker, period=period, interval=interval, auto_adjust=True, prepost=True, threads=True)
        
        # Handle different return types from yf.download
        if isinstance(data, tuple):
            df = data[0]  # Take the first element (DataFrame)
        else:
            df = data
            
        if df.empty:
            print(f"No data found for {ticker}")
            return pd.DataFrame(), period

        # Reset index to get Date as a column
        df = df.reset_index()
        
        # Fix column names - handle both string and tuple column names
        new_columns = []
        for col in df.columns:
            if isinstance(col, tuple):
                # If column is a tuple, take the first element and convert to string
                new_columns.append(str(col[0]).lower())
            elif isinstance(col, str):
                new_columns.append(col.lower())
            else:
                new_columns.append(str(col).lower())
        
        df.columns = new_columns
        
        # Ensure we have the required columns
        required_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
        for col in required_cols:
            if col not in df.columns:
                print(f"Missing required column: {col}")
                return pd.DataFrame(), period
        
        # Rename columns to match FINTA expectations
        df = df.rename(columns={
            'date': 'Date',
            'open': 'Open', 
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume'
        })
        
        # Calculate technical indicators
        df["RSI"] = TA.RSI(df)
        df["EMA_9"] = TA.EMA(df, 9)
        df["EMA_15"] = TA.EMA(df, 15)
        macd = TA.MACD(df)
        df["MACD"] = macd["MACD"]
        df["MACD_signal"] = macd["SIGNAL"]
        bb = TA.BBANDS(df)
        df["BB_upper"] = bb["BB_UPPER"]
        df["BB_lower"] = bb["BB_LOWER"]
        df["MOM"] = TA.MOM(df)
        df["STOCH_K"] = TA.STOCH(df)
        df["STOCH_D"] = df["STOCH_K"].rolling(3).mean()
        df["CCI"] = TA.CCI(df)
        df["ATR"] = TA.ATR(df)
        
        print(f"Successfully processed data for {ticker} - {len(df)} rows")
        return df, period
        
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        return pd.DataFrame(), period


# ------------------------------
# Generate Technical Signals
# ------------------------------
def generate_signals(df):
    df = df.dropna()
    if df.empty:
        return [], "HOLD", "⚪ FINAL CALL: HOLD"

    signals, score = [], 0
    latest = df.iloc[-1]

    if latest["RSI"] < 30:
        signals.append("🔼 RSI < 30 – Oversold (Buy)")
        score += 1
    elif latest["RSI"] > 70:
        signals.append("🔽 RSI > 70 – Overbought (Sell)")
        score -= 1
    else:
        signals.append("ℹ RSI Neutral")

    if latest["EMA_9"] > latest["EMA_15"]:
        signals.append("🟢 EMA 9 > EMA 15 – Bullish")
        score += 1
    else:
        signals.append("🔴 EMA 9 < EMA 15 – Bearish")
        score -= 1

    if latest["MACD"] > latest["MACD_signal"]:
        signals.append("📈 MACD crossover – Bullish")
        score += 1
    else:
        signals.append("📉 MACD crossover – Bearish")
        score -= 1

    if latest["Close"] > latest["BB_upper"]:
        signals.append("⚠ Price above BB – Overbought (Sell)")
        score -= 1
    elif latest["Close"] < latest["BB_lower"]:
        signals.append("⚠ Price below BB – Oversold (Buy)")
        score += 1
    else:
        signals.append("ℹ Price within BB range")

    if score >= 2:
        return signals, "BUY", f"🟢 FINAL CALL: BUY (+{score})"
    elif score <= -2:
        return signals, "SELL", f"🔴 FINAL CALL: SELL ({score})"
    else:
        return signals, "HOLD", f"⚪ FINAL CALL: HOLD ({score})"


# ------------------------------
# Chart Plot
# ------------------------------
def plot_chart(df, ticker):
    try:
        print(f"Creating chart for {ticker} with {len(df)} rows")
        print(f"DataFrame columns: {list(df.columns)}")
        
        fig = go.Figure()
        fig.add_trace(
            go.Candlestick(
                x=df["Date"],
                open=df["Open"],
                high=df["High"],
                low=df["Low"],
                close=df["Close"],
                name="Candlestick",
            )
        )
        fig.add_trace(go.Scatter(x=df["Date"], y=df["EMA_9"], line=dict(color="blue"), name="EMA 9"))
        fig.add_trace(go.Scatter(x=df["Date"], y=df["EMA_15"], line=dict(color="red"), name="EMA 15"))
        fig.add_trace(
            go.Scatter(x=df["Date"], y=df["BB_upper"], line=dict(color="green", dash="dot"), name="BB Upper")
        )
        fig.add_trace(
            go.Scatter(x=df["Date"], y=df["BB_lower"], line=dict(color="orange", dash="dot"), name="BB Lower")
        )
        fig.update_layout(
            title=f"{ticker} Technical Chart",
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
        )
        
        chart_html = pio.to_html(fig, full_html=False)
        print(f"Chart HTML generated successfully for {ticker}")
        return chart_html
        
    except Exception as e:
        print(f"Error creating chart for {ticker}: {str(e)}")
        return f"<p>Error creating chart: {str(e)}</p>"


# ------------------------------
# Gemini API (Fixed version)
# ------------------------------
def generate_gemini_summary(ticker, signals, final_signal, chart_data=None):
    try:
        api_key = "AIzaSyA-0sInmsLo0vCatagHYsJn3SN1cNkMS2g"  # Your API key
        
        prompt = f"""
        Write a concise, professional summary of this stock's technical analysis.

        Stock: {ticker}
        Signals: {', '.join(signals)}
        Final Signal: {final_signal}

        Include:
        - Market sentiment (2-3 sentences)
        - Key technical factors influencing the result
        - A brief risk disclaimer (no financial advice)
        Limit to 150 words.
        """

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "topK": 40,
                "topP": 0.95,
                "maxOutputTokens": 512
            }
        }

        response = requests.post(url, headers=headers, json=payload, timeout=30)
        data = response.json()

        if response.status_code == 200:
            if 'candidates' in data and data['candidates']:
                parts = data['candidates'][0].get('content', {}).get('parts', [])
                if parts and 'text' in parts[0]:
                    return parts[0]['text']
            return "No summary text found in Gemini response."
        else:
            return f"API Error: {response.status_code} - {data.get('error', {}).get('message', 'Unknown error')}"
    except Exception as e:
        return f"Error generating Gemini summary: {str(e)}"


# ------------------------------
# Authentication
# ------------------------------
def login_required(f):
    from functools import wraps

    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return wrapper


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user, pw = request.form["username"], request.form["password"]
        if user in DEMO_USERS and DEMO_USERS[user] == pw:
            session["user_id"] = user
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid credentials!", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
@login_required
def dashboard():
    chart_html, signals, final_signal, final_text = None, [], "", ""
    ticker = request.form.get("ticker", "AAPL")
    period = request.form.get("period", "1y")
    interval = request.form.get("interval", "1d")

    if request.method == "POST" and ticker:
        try:
            df, _ = get_data(ticker, period, interval)
            if not df.empty:
                signals, final_signal, final_text = generate_signals(df)
                chart_html = plot_chart(df, ticker)
                print(f"Chart generated for {ticker}")  # Debug
            else:
                print(f"No data found for {ticker}")  # Debug
        except Exception as e:
            print(f"Error generating chart for {ticker}: {str(e)}")  # Debug

    return render_template(
        "index.html",
        chart_html=chart_html,
        signals=signals,
        final_signal=final_signal,
        final_text=final_text,
        ticker=ticker,
        username=session.get("user_id"),
    )


@app.route("/gemini_summary", methods=["POST"])
@login_required
def gemini_summary():
    try:
        data = request.get_json()
        ticker = data.get('ticker')
        signals = data.get('signals', [])
        final_signal = data.get('final_signal')
        
        if not ticker or not signals:
            return {"error": "Missing required data for analysis"}
        
        summary = generate_gemini_summary(ticker, signals, final_signal)
        return {"summary": summary}
    except Exception as e:
        return {"error": f"Failed to generate summary: {str(e)}"}


if __name__ == "__main__":
    app.run(debug=True)
