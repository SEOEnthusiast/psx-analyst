import pandas as pd
import requests
import time

BASE = "https://api.psxlens.com/v1"
KMI30_TOP20 = ["LUCK","MEBL","OGDC","PPL","MARI","ENGRO","FFC","HUBC","SYS","UBL","MCB","BAFL","PSO","NML","MLCF","CHCC","FCCL","SEARL","GLAXO","TRG"]

def safe(x):
    try:
        if x is None: return 0
        return float(x)
    except: return 0

def find_deep(obj, wanted):
    # Poora JSON andar tak dhoondo - nested dict / list sab
    found = {}
    def walk(o):
        if isinstance(o, dict):
            for k,v in o.items():
                kl = str(k).lower()
                for w in wanted:
                    if kl == w.lower():
                        if safe(v) != 0 and w not in found:
                            found[w] = safe(v)
                walk(v)
        elif isinstance(o, list):
            for item in o:
                walk(item)
    walk(obj)
    return found

# Screener ek dafa lo - sab ka P/E + Div ek saath
SCREENER = {}
try:
    r = requests.get(f"{BASE}/screener?limit=500", timeout=30)
    if r.status_code == 200:
        j = r.json()
        arr = j.get('data', j)
        if isinstance(arr, dict):
            for k in ['results','stocks','data','items']:
                if k in arr and isinstance(arr[k], list):
                    arr = arr[k]; break
        if isinstance(arr, list):
            for row in arr:
                if isinstance(row, dict):
                    sym = str(row.get('symbol','') or row.get('ticker','')).upper()
                    if sym:
                        SCREENER[sym] = row
    print(f"Screener loaded: {len(SCREENER)} stocks")
except Exception as e:
    print(f"Screener fail: {e}")

def get_score(ticker):
    print(f"--- {ticker} ---")
    d = {}
    try:
        r = requests.get(f"{BASE}/stocks/{ticker}", timeout=30)
        if r.status_code == 200:
            d = r.json()
    except Exception as e:
        print(f"{ticker} stocks fail: {e}")

    # Screener se bhi data lo
    scr = SCREENER.get(ticker, {})

    # Deep search - sab jagah se
    combined = {"stocks": d, "screener": scr}
    f = find_deep(combined, ['pe','pe_ratio','priceToEarnings','trailingPE','peRatio','PERatio','price','currentPrice','lastPrice','close','eps','earningsPerShare','dividendYield','dividend_yield','divYield','yield','high52','fiftyTwoWeekHigh','week52High','low52','fiftyTwoWeekLow','week52Low','roe','returnOnEquity','pb','priceToBook','marketCap'])

    price = f.get('price', 0) or f.get('currentPrice', 0) or f.get('lastPrice', 0) or f.get('close', 0)
    pe = f.get('pe', 0) or f.get('pe_ratio', 0) or f.get('priceToEarnings', 0)
    eps = f.get('eps', 0) or f.get('earningsPerShare', 0)
    div_yield = f.get('dividendYield', 0) or f.get('dividend_yield', 0) or f.get('divYield', 0) or f.get('yield', 0)
    if 0 < div_yield < 1: div_yield = div_yield * 100
    high52 = f.get('high52', 0) or f.get('fiftyTwoWeekHigh', 0) or f.get('week52High', 0)
    low52 = f.get('low52', 0) or f.get('fiftyTwoWeekLow', 0) or f.get('week52Low', 0)
    roe = f.get('roe', 0) or f.get('returnOnEquity', 0)
    if 0 < roe < 1: roe = roe * 100
    pb = f.get('pb', 0) or f.get('priceToBook', 0)

    print(f"{ticker} parsed: price={price} pe={pe} eps={eps} div={div_yield} roe={roe} high52={high52} low52={low52}")

    # Financials - Profit Growth
    profit_growth = 0
    net_margin = 0
    try:
        r = requests.get(f"{BASE}/financials/{ticker}", timeout=30)
        if r.status_code == 200:
            fj = r.json()
            ff = find_deep(fj, ['netIncome','net_income','revenue','totalRevenue'])
            # Financials list hai to pehle 2 saal compare karo
            arr = fj.get('data', fj)
            if isinstance(arr, dict):
                for k in ['annual','quarterly','statements']:
                    if k in arr and isinstance(arr[k], list): arr = arr[k]; break
            if isinstance(arr, list) and len(arr) >= 2:
                def gv(row, *names):
                    for n in names:
                        for kk in row.keys():
                            if str(kk).lower() == n.lower(): return safe(row.get(kk))
                    return 0
                c = arr[0]; p = arr[1]
                ni_c = gv(c,'netIncome','net_income','profit','netProfit')
                ni_p = gv(p,'netIncome','net_income','profit','netProfit')
                rev_c = gv(c,'revenue','totalRevenue','sales')
                if ni_p != 0: profit_growth = ((ni_c-ni_p)/abs(ni_p))*100
                if rev_c != 0: net_margin = (ni_c/rev_c)*100
    except Exception as e:
        print(f"{ticker} fin fail: {e}")

    time.sleep(0.5)

    # AB KOI FAKE DEFAULT NAHI - agar data nahi to NO DATA
    missing = []
    if price == 0: missing.append("Price")
    if pe == 0: missing.append("P/E")
    if div_yield == 0: missing.append("Div")

    if price == 0 or pe == 0:
        return {"Ticker": ticker, "Price": round(price,2), "P/E": round(pe,2), "P/B": round(pb,2), "EPS": round(eps,2), "ROE %": round(roe,1), "Net Margin %": round(net_margin,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "52W Position": "No Data", "Value (25)": 0, "Growth (25)": 0, "Quality (20)": 0, "Dividend (15)": 0, "Momentum (15)": 0, "Total Score /100": 0, "Decision": f"NO DATA - Missing {','.join(missing)}"}

    value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5
    growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 0
    quality = 0
    if roe > 25: quality += 12
    elif roe > 18: quality += 10
    elif roe > 12: quality += 6
    elif roe > 0: quality += 3
    if net_margin > 20: quality += 8
    elif net_margin > 10: quality += 5
    elif net_margin > 0: quality += 2

    dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 2
    momentum = 7
    pos_str = "Unknown"
    if high52 > 0 and low52 > 0 and high52 != low52:
        pos = ((price - low52)/(high52 - low52))*100
        pos_str = f"{round(pos)}% of 52W"
        momentum = 15 if pos > 70 else 10 if pos > 40 else 5 if pos > 20 else 0

    total = value + growth + quality + dividend + momentum
    decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"
    return {"Ticker": ticker, "Price": round(price,2), "P/E": round(pe,2), "P/B": round(pb,2), "EPS": round(eps,2), "ROE %": round(roe,1), "Net Margin %": round(net_margin,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "52W Position": pos_str, "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality, "Dividend (15)": dividend, "Momentum (15)": momentum, "Total Score /100": total, "Decision": decision}

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(get_score(sys.argv[1].upper().strip()))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
