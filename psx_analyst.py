import pandas as pd
import requests
import time

BASE = "https://api.psxlens.com/v1"

# SAHI KMI-30 SHARIA LIST - UBL / MCB / BAFL NIKAL DIYE (Conventional Banks)
# MEBL hai kyunki wo Islamic Bank hai
KMI_SHARIA_20 = [
    "LUCK","MEBL","OGDC","PPL","MARI",
    "ENGRO","FFC","EFERT","HUBC","SYS",
    "PSO","NML","MLCF","CHCC","FCCL",
    "SEARL","GLAXO","TRG","MTL","ILP"
]

def safe(x):
    try:
        if x is None: return 0
        return float(x)
    except: return 0

def find_deep(obj, wanted):
    found = {}
    def walk(o):
        if isinstance(o, dict):
            for k,v in o.items():
                kl = str(k).lower()
                for w in wanted:
                    if kl == w.lower() and w not in found and safe(v) != 0:
                        found[w] = safe(v)
                walk(v)
        elif isinstance(o, list):
            for item in o: walk(item)
    walk(obj)
    return found

def get_1y_return(ticker):
    # /v1/prices/{ticker}?range=1Y - format: data me list ya dict me prices
    try:
        r = requests.get(f"{BASE}/prices/{ticker}?range=1Y", timeout=30)
        if r.status_code != 200: return 0, "No Data"
        j = r.json()
        arr = None
        # 4 possible formats try karo
        if isinstance(j, list): arr = j
        elif isinstance(j, dict):
            d = j.get('data', j)
            if isinstance(d, list): arr = d
            elif isinstance(d, dict):
                for k in ['prices','history','data','items','candles']:
                    if k in d and isinstance(d[k], list):
                        arr = d[k]; break
        if not arr or len(arr) < 50:
            return 0, "No Data"
        closes = []
        for row in arr:
            if isinstance(row, dict):
                for ck in ['close','Close','c','price']:
                    if ck in row and safe(row.get(ck)) > 0:
                        closes.append(safe(row.get(ck))); break
            elif isinstance(row, (int,float)) and safe(row) > 0:
                closes.append(safe(row))
        if len(closes) < 50: return 0, "No Data"
        first = closes[0]; last = closes[-1]
        ret = ((last - first)/first)*100 if first != 0 else 0
        return ret, f"{round(ret,1)}% in 1Y"
    except Exception as e:
        print(f"{ticker} prices fail: {e}")
        return 0, "No Data"

def get_score(ticker):
    d = {}
    try:
        r = requests.get(f"{BASE}/stocks/{ticker}", timeout=30)
        if r.status_code == 200: d = r.json()
    except Exception as e:
        print(f"{ticker} stocks fail: {e}")

    f = find_deep(d, ['pe','pe_ratio','priceToEarnings','price','currentPrice','lastPrice','close','eps','earningsPerShare','dividendYield','dividend_yield','divYield','yield'])
    price = f.get('price',0) or f.get('currentPrice',0) or f.get('lastPrice',0) or f.get('close',0)
    pe = f.get('pe',0) or f.get('pe_ratio',0) or f.get('priceToEarnings',0)
    eps = f.get('eps',0) or f.get('earningsPerShare',0)
    div_yield = f.get('dividendYield',0) or f.get('dividend_yield',0) or f.get('divYield',0) or f.get('yield',0)
    if 0 < div_yield < 1: div_yield = div_yield * 100

    ret_1y, ret_str = get_1y_return(ticker)
    time.sleep(0.5)

    if price == 0 or pe == 0:
        return {"Ticker": ticker, "Sharia": "YES", "Price": round(price,2), "P/E": round(pe,2), "EPS": round(eps,2), "Div Yield %": round(div_yield,2), "1Y Return %": round(ret_1y,1), "Value (35)": 0, "Dividend (30)": 0, "Momentum (35)": 0, "Total Score /100": 0, "Decision": "NO DATA"}

    # PROPER SCORING - Sirf jo data hai usi pe
    # 1. VALUE (35) - P/E jitna kam, utna sasta
    value = 35 if 0 < pe < 6 else 28 if pe < 9 else 20 if pe < 13 else 10 if pe < 20 else 5
    # EPS negative hai to Value kam karo - loss wali company sasti nahi hoti
    if eps < 0: value = 5

    # 2. DIVIDEND (30) - Dividend jitna zyada, utna acha
    dividend = 30 if div_yield > 8 else 24 if div_yield > 5 else 15 if div_yield > 2 else 5 if div_yield > 0 else 0

    # 3. MOMENTUM (35) - 1 saal me kitna barha
    momentum = 35 if ret_1y > 30 else 28 if ret_1y > 15 else 20 if ret_1y > 0 else 10 if ret_1y > -10 else 0

    total = value + dividend + momentum
    decision = "STRONG BUY" if total >= 75 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

    return {"Ticker": ticker, "Sharia": "YES", "Price": round(price,2), "P/E": round(pe,2), "EPS": round(eps,2), "Div Yield %": round(div_yield,2), "1Y Return %": round(ret_1y,1), "1Y Return": ret_str, "Value (35)": value, "Dividend (30)": dividend, "Momentum (35)": momentum, "Total Score /100": total, "Decision": decision}

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(get_score(sys.argv[1].upper().strip()))
    else:
        results = [get_score(t) for t in KMI_SHARIA_20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
