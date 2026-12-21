import pandas as pd
import requests
import time

# PSX Lens - Free, No Key Needed
BASE = "https://api.psxlens.com/v1"

KMI30_TOP20 = ["LUCK","MEBL","OGDC","PPL","MARI","ENGRO","FFC","HUBC","SYS","UBL","MCB","BAFL","PSO","NML","MLCF","CHCC","FCCL","SEARL","GLAXO","TRG"]

def safe(x):
    try:
        if x is None: return 0
        return float(x)
    except:
        return 0

def get_from_api(ticker):
    # Try 1: /v1/stocks/{symbol} - sab kuch ek call me
    try:
        r = requests.get(f"{BASE}/stocks/{ticker}", timeout=30)
        if r.status_code == 200:
            j = r.json()
            # data kabhi direct hota hai, kabhi 'data' ke andar
            d = j.get('data', j) if isinstance(j, dict) else {}
            return d
    except Exception as e:
        print(f"{ticker} stocks API fail: {e}")
    # Try 2: /v1/quotes/{symbol} - sirf price ke liye
    try:
        r = requests.get(f"{BASE}/quotes/{ticker}", timeout=30)
        if r.status_code == 200:
            j = r.json()
            d = j.get('data', j) if isinstance(j, dict) else {}
            return d
    except Exception as e:
        print(f"{ticker} quotes API fail: {e}")
    return {}

def get_score(ticker):
    print(f"Fetching {ticker} from PSX Lens...")
    d = get_from_api(ticker)
    time.sleep(0.5)

    # PSX Lens ke alag-alag naam ho sakte hain, is liye sab try karo
    # Price
    price = 0
    for k in ['price','currentPrice','lastPrice','close','ldcp','current']:
        if k in d and safe(d.get(k)) > 0:
            price = safe(d.get(k)); break
    # Agar quote alag object me hai
    if price == 0 and 'quote' in d and isinstance(d['quote'], dict):
        q = d['quote']
        for k in ['price','currentPrice','lastPrice','close']:
            if k in q and safe(q.get(k)) > 0:
                price = safe(q.get(k)); break

    # Ratios - kabhi 'ratios' me, kabhi direct
    ratios = d.get('ratios', d) if isinstance(d, dict) else {}
    if not isinstance(ratios, dict): ratios = {}

    def pick(*keys):
        for k in keys:
            if k in d and safe(d.get(k)) != 0: return safe(d.get(k))
            if k in ratios and safe(ratios.get(k)) != 0: return safe(ratios.get(k))
        return 0

    pe = pick('pe','pe_ratio','priceToEarnings','trailingPE','p_e')
    roe = pick('roe','returnOnEquity','return_on_equity')
    div_yield = pick('dividendYield','dividend_yield','divYield','yield')
    pb = pick('pb','priceToBook','p_b','pb_ratio')

    # Profit Growth - financials se
    profit_growth = pick('earningsGrowth','profitGrowth','growth')
    if profit_growth == 0:
        try:
            fin = d.get('financials', {})
            # PSX Lens financials annual / quarterly ho sakte hain
            # Simple: agar net income list mili to compare karo
            pass
        except: pass

    # Agar price hi nahi mila to FAKE score mat banao
    if price == 0:
        print(f"{ticker}: NO PRICE from API, full response keys: {list(d.keys())[:10]}")
        return {
            "Ticker": ticker, "Price": 0, "P/E": round(pe,2), "P/B": round(pb,2),
            "ROE %": round(roe,1), "Div Yield %": round(div_yield,2),
            "Profit Growth %": 0, "Debt/Equity": 0,
            "Price vs 200DMA": "No Data",
            "Value (25)": 0, "Growth (25)": 0, "Quality (20)": 0,
            "Dividend (15)": 0, "Momentum (15)": 0,
            "Total Score /100": 0, "Decision": "NO DATA - Check Log"
        }

    # 200DMA ke liye price history
    momentum = 7
    price_vs = "Unknown"
    try:
        r = requests.get(f"{BASE}/prices/{ticker}?range=1Y", timeout=30)
        if r.status_code == 200:
            pj = r.json()
            arr = pj.get('data', pj)
            if isinstance(arr, list) and len(arr) > 200:
                closes = []
                for row in arr:
                    if isinstance(row, dict):
                        for ck in ['close','Close','c']:
                            if ck in row and safe(row.get(ck)) > 0:
                                closes.append(safe(row.get(ck))); break
                if len(closes) > 200:
                    ma200 = sum(closes[-200:]) / 200
                    momentum = 15 if price > ma200 else 0
                    price_vs = "Above" if price > ma200 else "Below"
    except Exception as e:
        print(f"{ticker} history fail: {e}")

    value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5 if pe > 0 else 10
    growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 10
    quality = 0
    if roe > 25: quality += 12
    elif roe > 18: quality += 10
    elif roe > 12: quality += 6
    elif roe > 0: quality += 3
    else: quality += 5  # ROE na mile to neutral
    quality += 5  # Debt ka data PSX Lens me alag hota hai, is liye neutral 5

    dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 5
    total = value + growth + quality + dividend + momentum
    decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

    return {
        "Ticker": ticker, "Price": round(price,2),
        "P/E": round(pe,2), "P/B": round(pb,2), "ROE %": round(roe,1),
        "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1),
        "Debt/Equity": 0, "Price vs 200DMA": price_vs,
        "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality,
        "Dividend (15)": dividend, "Momentum (15)": momentum,
        "Total Score /100": total, "Decision": decision
    }

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(get_score(sys.argv[1].upper().strip()))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
