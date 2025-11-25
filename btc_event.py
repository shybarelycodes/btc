import time
import requests
import pandas as pd



TELEGRAM_BOT_TOKEN = "enter here"
TELEGRAM_CHAT_ID = put here


KRAKEN_PAIR = "XBTUSD"


INTERVALS = {
    "1h": 60,
    "4h": 240
}

CANDLE_LIMIT = 200         
SLEEP_SECONDS = 300        

ALERT_UP_THRESHOLD = 65    
ALERT_DOWN_THRESHOLD = 35  




def fetch_kraken_ohlc(pair, interval_minutes, limit=CANDLE_LIMIT):
    """
    Fetch recent OHLC data from Kraken public API.
    Returns a pandas DataFrame with open_time, close_time, open, high, low, close, volume.
    """
    url = "https://api.kraken.com/0/public/OHLC"
    params = {
        "pair": pair,
        "interval": interval_minutes
        
    }
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    if data.get("error"):
        raise Exception(f"Kraken API error: {data['error']}")

    
    result = data["result"]
    
    pair_key = None
    for k in result.keys():
        if k != "last":
            pair_key = k
            break

    if pair_key is None:
        raise Exception("No OHLC data found in Kraken response.")

    ohlc_list = result[pair_key]

    
    cols = ["time", "open", "high", "low", "close", "vwap", "volume", "count"]
    df = pd.DataFrame(ohlc_list, columns=cols)

    
    df["time"] = pd.to_datetime(df["time"].astype(int), unit="s")
    numeric_cols = ["open", "high", "low", "close", "vwap", "volume", "count"]
    df[numeric_cols] = df[numeric_cols].astype(float)

    
    df["open_time"] = df["time"]
    
    df["close_time"] = df["time"] + pd.to_timedelta(interval_minutes, unit="m")

    
    if len(df) > limit:
        df = df.iloc[-limit:]

    
    df = df[["open_time", "close_time", "open", "high", "low", "close", "volume"]]

    return df




def ema(series, length):
    return series.ewm(span=length, adjust=False).mean()


def rsi(series, length=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=length).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=length).mean()
    rs = gain / (loss + 1e-9)  
    rsi_val = 100 - (100 / (1 + rs))
    return rsi_val




def compute_probabilities_for_interval(df, interval_label):
    """
    Given candles for one timeframe, compute Up/Down probability
    based on EMAs, RSI, candle direction, and volume spike.
    Returns (up_prob, down_prob, debug_string).
    """
    close = df["close"]
    open_ = df["open"]
    volume = df["volume"]

    
    df["EMA20"] = ema(close, 20)
    df["EMA50"] = ema(close, 50)
    df["EMA200"] = ema(close, 200)
    df["RSI14"] = rsi(close, 14)

    last = df.iloc[-1]
    prev_20 = df.iloc[-21:-1]  

    score = 50  

    
    if last["close"] > last["EMA200"]:
        score += 10
    elif last["close"] < last["EMA200"]:
        score -= 10

    
    if last["EMA20"] > last["EMA50"]:
        score += 10
    elif last["EMA20"] < last["EMA50"]:
        score -= 10

    
    if last["RSI14"] > 55:
        score += 10
    elif last["RSI14"] < 45:
        score -= 10

    
    if last["close"] > last["open"]:
        score += 5
    elif last["close"] < last["open"]:
        score -= 5

    
    avg_vol_20 = prev_20["volume"].mean()
    vol_spike = last["volume"] > 1.2 * avg_vol_20

    if vol_spike and last["close"] > last["open"]:
        score += 10  
    elif vol_spike and last["close"] < last["open"]:
        score -= 10  

    
    score = max(0, min(100, score))

    up_prob = score
    down_prob = 100 - score

    debug = (
        f"[{interval_label}] "
        f"Close={last['close']:.2f}, "
        f"EMA20={last['EMA20']:.2f}, EMA50={last['EMA50']:.2f}, EMA200={last['EMA200']:.2f}, "
        f"RSI14={last['RSI14']:.2f}, "
        f"Vol={last['volume']:.4f}, AvgVol20={avg_vol_20:.4f}, "
        f"UpProb={up_prob:.1f}%, DownProb={down_prob:.1f}%"
    )

    return up_prob, down_prob, debug



def send_telegram_message(text):
    """
    Send a message to your Telegram chat.
    """
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
    }
    try:
        resp = requests.post(url, data=payload, timeout=10)
        if not resp.ok:
            print("Error sending Telegram message:", resp.text)
    except Exception as e:
        print("Exception while sending Telegram message:", e)



def main():
    print("Starting BTC (Kraken) probability bot... Press Ctrl+C to stop.\n")

    while True:
        try:
            up_probs = []
            down_probs = []
            debug_lines = []

            
            for label, minutes in INTERVALS.items():
                df = fetch_kraken_ohlc(KRAKEN_PAIR, minutes, limit=CANDLE_LIMIT)
                up, down, debug = compute_probabilities_for_interval(df, label)
                up_probs.append(up)
                down_probs.append(down)
                debug_lines.append(debug)
                print(debug)

            
            final_up = sum(up_probs) / len(up_probs)
            final_down = 100 - final_up

            print(f"Combined UpProb={final_up:.1f}%, DownProb={final_down:.1f}%")

            direction = None
            emoji = ""

            if final_up >= ALERT_UP_THRESHOLD:
                direction = "BULLISH"
                emoji = "📈"
            elif final_up <= ALERT_DOWN_THRESHOLD:
                direction = "BEARISH"
                emoji = "📉"

            if direction:
                message = (
                    f"{emoji} {direction} analysis for BTC/USD (Kraken {KRAKEN_PAIR})\n"
                    f"Timeframes: {', '.join(INTERVALS.keys())}\n"
                    f"Up Probability: {final_up:.1f}%\n"
                    f"Down Probability: {final_down:.1f}%\n\n"
                    "Details:\n" +
                    "\n".join(debug_lines)
                )
                print("SOLID HIT! Sending Telegram message...\n")
                send_telegram_message(message)
            else:
                print("No solid hit this round.\n")

        except Exception as e:
            print("Error in main loop:", e, "\n")

        print(f"Sleeping for {SLEEP_SECONDS} seconds...\n")
        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
