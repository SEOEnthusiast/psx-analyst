import pandas as pd
import requests
import time
import json

BASE = "https://api.psxlens.com/v1"
KMI30_TOP20 = ["LUCK","MEBL","OGDC","PPL","MARI","ENGRO","FFC","HUBC","SYS","UBL","MCB","BAFL","PSO","NML","MLCF","CHCC","FCCL","SEARL","GLAXO","TRG"]

def safe(x):
    try:
        if x is None: return 0
        return float(x)
    except: return 0

def get_score(ticker, debug=False):
    # 1. Price + Ratios - stocks endpoint
    d = {}
    try:
        r = requests.get(f"{BASE}/stocks/{ticker}", timeout=30)
        if r.status_code == 200:
            j = r.json()
            d = j.get('data', j) if isinstance(j, dict) else {}
            if debug:
                print(f"=== DEBUG {ticker} FULL RESPONSE ===")
                print(json.dumps(j, indent=2)[:5000])
                print(f"=== KEYS in data: {list(d.keys()) if isinstance(d, dict) else 'not dict'} ===")
                if isinstance(d, dict) and 'ratios' in d:
                    print(f"RATIOS KEYS: {list(d['ratios'].keys()) if isinstance(d['ratios'], dict) else d['ratios']}")
                if isinstance(d, dict) and 'fundamentals' in d:
                    print(f"FUNDAMENTALS KEYS: {list(d['fundamentals'].keys()) if isinstance(d['fundamentals'], dict) else 'list'}")
    except Exception as e:
        print(f"{ticker} stocks fail: {e}")

    # 2. Company / Fundamentals endpoint bhi try karo - ROE wahan hota hai
    fund = {}
    for endpoint in [f"{BASE}/stocks/{ticker}/fundamentals", f"{BASE}/company/{ticker}", f"{BASE}/fundamentals/{ticker}", f"{BASE}/stocks/{ticker}/financials"]:
        try:
            r = requests.get(endpoint, timeout=20)
            if r.status_code == 200:
                fj = r.json()
                fd = fj.get('data', fj) if isinstance(fj, dict) else {}
                if fd:
                    fund.update(fd if isinstance(fd, dict) else {})
                    if debug:
                        print(f"FOUND FUND endpoint: {endpoint} keys: {list(fd.keys())[:20] if isinstance(fd, dict) else 'list'}")
                    break
        except: pass

    # Merge sab
    all_data = {}
    if isinstance(d, dict): all_data.update(d)
    if isinstance(fund, dict): all_data.update(fund)
    # ratios ko bhi upar le aao
    if isinstance(d, dict) and 'ratios' in d and isinstance(d['ratios'], dict):
        for k,v in d['ratios'].items():
            if k not in all_data: all_data[k]=v
    if isinstance(d, dict) and 'fundamentals' in d and isinstance(d['fundamentals'], dict):
        for k,v in d['fundamentals'].items():
            if k not in all_data: all_data[k]=v

    def pick(*keys):
        for k in keys:
            # case-insensitive bhi try karo
            for kk in list(all_data.keys()):
                if kk.lower() == k.lower() and safe(all_data.get(kk)) != 0:
                    return safe(all_data.get(kk))
            if k in all_data and safe(all_data.get(k)) != 0:
                return safe(all_data.get(k))
        return 0

    price = pick('price','currentPrice','lastPrice','close','ldcp','current','marketPrice','last_price')
    # quote ke andar bhi
    if price == 0 and isinstance(d, dict) and 'quote' in d and isinstance(d['quote'], dict):
        for k,v in d['quote'].items():
            if safe(v) > 0 and 'price' in k.lower(): price = safe(v); break

    pe = pick('pe','pe_ratio','priceToEarnings','trailingPE','p_e','peRatio','PERatio')
    roe = pick('roe','returnOnEquity','return_on_equity','returnOnEquityTTM','roe_ttm')
    div_yield = pick('dividendYield','dividend_yield','divYield','yield','dividend_yield_ttm')
    # Dividend agar 0.02 jaisa chota hai to wo decimal hai, % banao
    if 0 < div_yield < 1:
        div_yield = div_yield * 100
    pb = pick('pb','priceToBook','p_b','pb_ratio','price_to_book')
    profit_growth = pick('earningsGrowth','profitGrowth','growth','earnings_growth','netIncomeGrowth')
    if 0 < profit_growth < 2:
        profit_growth = profit_growth * 100

    if debug:
        print(f"{ticker} PARSED: price={price} pe={pe} roe={roe} div={div_yield} pb={pb} growth={profit_growth}")

    if price == 0:
        return {"Ticker": ticker, "Price": 0, "P/E": round(pe,2), "P/B": round(pb,2), "ROE %": round(roe,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "Debt/Equity": 0, "Price vs 200DMA": "No Data", "Value (25)": 0, "Growth (25)": 0, "Quality (20)": 0, "Dividend (15)": 0, "Momentum (15)": 0, "Total Score /100": 0, "Decision": "NO DATA"}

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
                    ma200 = sum(closes[-200:])/200
                    momentum = 15 if price > ma200 else 0
                    price_vs = "Above" if price > ma200 else "Below"
    except: pass

    value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5 if pe > 0 else 10
    growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 10
    quality = 0
    if roe > 25: quality += 12
    elif roe > 18: quality += 10
    elif roe > 12: quality += 6
    elif roe > 0: quality += 3
    else: quality += 5
    quality += 5
    dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 5
    total = value + growth + quality + dividend + momentum
    decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

    return {"Ticker": ticker, "Price": round(price,2), "P/E": round(pe,2), "P/B": round(pb,2), "ROE %": round(roe,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "Debt/Equity": 0, "Price vs 200DMA": price_vs, "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality, "Dividend (15)": dividend, "Momentum (15)": momentum, "Total Score /100": total, "Decision": decision}

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(get_score(sys.argv[1].upper().strip(), debug=True))
    else:
        # Pehle 1 stock ka debug print karo taake log me keys nazar aayein
        print(get_score("OGDC", debug=True))
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
