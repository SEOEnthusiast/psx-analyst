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

def get_score(ticker):
    d = {}
    try:
        r = requests.get(f"{BASE}/stocks/{ticker}", timeout=30)
        if r.status_code == 200:
            j = r.json()
            d = j.get('data', j) if isinstance(j, dict) else {}
    except Exception as e:
        print(f"{ticker} stocks fail: {e}")

    # Financials - income statement se Growth nikalenge
    fin_list = []
    try:
        r = requests.get(f"{BASE}/financials/{ticker}", timeout=30)
        if r.status_code == 200:
            fj = r.json()
            fd = fj.get('data', fj)
            if isinstance(fd, dict):
                # annual / quarterly / statements me se koi ek
                for k in ['annual','quarterly','statements','financials','incomeStatement','data']:
                    if k in fd and isinstance(fd[k], list):
                        fin_list = fd[k]; break
                if not fin_list and 'annual' in fd:
                    fin_list = fd['annual']
            elif isinstance(fd, list):
                fin_list = fd
    except Exception as e:
        print(f"{ticker} financials fail: {e}")

    def pick(*keys):
        for k in keys:
            for kk in list(d.keys()):
                if kk.lower() == k.lower() and safe(d.get(kk)) != 0:
                    return safe(d.get(kk))
        return 0

    price = pick('price','currentPrice','lastPrice','close','ldcp','current','marketPrice')
    if price == 0 and isinstance(d.get('quote'), dict):
        for k,v in d['quote'].items():
            if 'price' in k.lower() and safe(v) > 0: price = safe(v); break

    pe = pick('pe','pe_ratio','priceToEarnings','trailingPE','peRatio')
    div_yield = pick('dividendYield','dividend_yield','divYield','yield')
    if 0 < div_yield < 1: div_yield = div_yield * 100

    # 52-week range - momentum ke liye
    high52 = pick('high52','fiftyTwoWeekHigh','week52High','high_52','52wHigh')
    low52 = pick('low52','fiftyTwoWeekLow','week52Low','low_52','52wLow')
    # ratios / technicals ke andar bhi ho sakta hai
    for sub in ['ratios','technicals','profile']:
        if isinstance(d.get(sub), dict):
            for k,v in d[sub].items():
                if '52' in k.lower() and 'high' in k.lower() and safe(v)>0: high52 = safe(v)
                if '52' in k.lower() and 'low' in k.lower() and safe(v)>0: low52 = safe(v)

    # Profit Growth + EPS + Net Margin - financials se
    profit_growth = 0
    eps = pick('eps','epsTTM','earningsPerShare')
    net_margin = 0
    try:
        if len(fin_list) >= 2:
            # har row me alag naam ho sakte hain - netIncome / revenue dhoondo
            def get_val(row, *names):
                for n in names:
                    for kk in row.keys():
                        if kk.lower() == n.lower():
                            return safe(row.get(kk))
                return 0
            curr = fin_list[0]; prev = fin_list[1]
            ni_curr = get_val(curr, 'netIncome','net_income','profit','netProfit','profitAfterTax')
            ni_prev = get_val(prev, 'netIncome','net_income','profit','netProfit','profitAfterTax')
            rev_curr = get_val(curr, 'revenue','totalRevenue','sales','turnover')
            if ni_prev != 0 and ni_curr != 0:
                profit_growth = ((ni_curr - ni_prev)/abs(ni_prev))*100
            if rev_curr != 0 and ni_curr != 0:
                net_margin = (ni_curr/rev_curr)*100
            # EPS bhi financials se
            eps_fin = get_val(curr, 'eps','earningsPerShare','basicEPS')
            if eps_fin != 0: eps = eps_fin
    except Exception as e:
        print(f"{ticker} fin calc fail: {e}")

    if price == 0:
        return {"Ticker": ticker, "Price": 0, "P/E": round(pe,2), "P/B": 0, "EPS": round(eps,2), "Net Margin %": round(net_margin,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "52W Position": "No Data", "Value (25)": 0, "Growth (25)": 0, "Quality (20)": 0, "Dividend (15)": 0, "Momentum (15)": 0, "Total Score /100": 0, "Decision": "NO DATA"}

    # Momentum - 52W Position se
    momentum = 7
    pos_str = "Unknown"
    if high52 > 0 and low52 > 0 and high52 != low52:
        pos = ((price - low52)/(high52 - low52))*100
        pos_str = f"{round(pos)}% of 52W"
        momentum = 15 if pos > 70 else 10 if pos > 40 else 5 if pos > 20 else 0

    # Scoring - ROE ki jagah Net Margin + EPS
    value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5 if pe > 0 else 10
    growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 5 if profit_growth != 0 else 10
    quality = 0
    if net_margin > 25: quality += 12
    elif net_margin > 15: quality += 10
    elif net_margin > 8: quality += 6
    elif net_margin > 0: quality += 3
    else: quality += 5
    if eps > 0: quality += 8
    else: quality += 2

    dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 5
    total = value + growth + quality + dividend + momentum
    decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

    return {"Ticker": ticker, "Price": round(price,2), "P/E": round(pe,2), "P/B": 0, "EPS": round(eps,2), "Net Margin %": round(net_margin,1), "Div Yield %": round(div_yield,2), "Profit Growth %": round(profit_growth,1), "52W Position": pos_str, "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality, "Dividend (15)": dividend, "Momentum (15)": momentum, "Total Score /100": total, "Decision": decision}

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(get_score(sys.argv[1].upper().strip()))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
