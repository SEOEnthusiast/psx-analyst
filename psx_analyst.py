import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time

KMI30_TOP20 = [
    "LUCK.KA", "MEBL.KA", "OGDC.KA", "PPL.KA", "MARI.KA",
    "ENGRO.KA", "FFC.KA", "HUBC.KA", "SYS.KA", "UBL.KA",
    "MCB.KA", "BAFL.KA", "PSO.KA", "NML.KA", "MLCF.KA",
    "CHCC.KA", "FCCL.KA", "SEARL.KA", "GLAXO.KA", "TRG.KA"
]

def safe(x):
    try:
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return 0
        return float(x)
    except:
        return 0

def get_price_v3(ticker):
    # Try 1: fast_info - history se alag hai
    try:
        t = yf.Ticker(ticker)
        p = safe(t.fast_info.get('lastPrice', 0))
        if p > 0:
            return p, "fast_info"
    except Exception as e:
        print(f"{ticker} fast_info fail: {e}")

    # Try 2: Yahoo Chart API direct with browser header
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=1y&interval=1d"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        r = requests.get(url, headers=headers, timeout=20)
        if r.status_code == 200:
            data = r.json()
            result = data['chart']['result'][0]
            closes = result['indicators']['quote'][0]['close']
            closes = [c for c in closes if c is not None]
            if closes:
                return safe(closes[-1]), "chart_api"
            # meta se bhi try karo
            meta_price = safe(result['meta'].get('regularMarketPrice', 0))
            if meta_price > 0:
                return meta_price, "chart_meta"
        else:
            print(f"{ticker} chart API status: {r.status_code}")
    except Exception as e:
        print(f"{ticker} chart API fail: {e}")

    # Try 3: normal history - last chance
    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="5d")
        if len(hist) > 0:
            return safe(hist['Close'].iloc[-1]), "history"
    except Exception as e:
        print(f"{ticker} history fail: {e}")

    return 0, "failed"

def get_score(ticker):
    try:
        # Price pehle le lo V3 se
        price, source = get_price_v3(ticker)
        print(f"{ticker}: Price {price} from {source}")
        time.sleep(1)  # Yahoo ko thora gap do, warna block karega

        stock = yf.Ticker(ticker)
        info = {}
        try:
            info = stock.info
        except:
            info = {}

        # Agar price hi nahi mila to fake score mat banao
        if price == 0:
            return {
                "Ticker": ticker.replace(".KA",""), "Price": 0,
                "P/E": round(safe(info.get('trailingPE', 0)), 2),
                "P/B": round(safe(info.get('priceToBook', 0)), 2),
                "ROE %": 0, "Div Yield %": 0, "Profit Growth %": 0, "Debt/Equity": 0,
                "Price vs 200DMA": "No Data",
                "Value (25)": 0, "Growth (25)": 0, "Quality (20)": 0,
                "Dividend (15)": 0, "Momentum (15)": 0,
                "Total Score /100": 0, "Decision": "NO DATA - Yahoo Blocked"
            }

        pe = safe(info.get('trailingPE', 0))
        if pe == 0:
            try:
                fin = stock.financials
                if fin is not None and not fin.empty and 'Basic EPS' in fin.index:
                    eps = safe(fin.loc['Basic EPS'].iloc[0])
                    if eps > 0: pe = price / eps
            except: pass

        roe = safe(info.get('returnOnEquity', 0))
        if roe > 0 and roe < 2: roe = roe * 100
        if roe == 0:
            try:
                fin = stock.financials
                bal = stock.balance_sheet
                if fin is not None and bal is not None and not fin.empty and not bal.empty:
                    ni = safe(fin.loc['Net Income'].iloc[0]) if 'Net Income' in fin.index else 0
                    eq = 0
                    for k in ['Total Stockholder Equity','Stockholders Equity','Total Equity']:
                        if k in bal.index:
                            eq = safe(bal.loc[k].iloc[0]); break
                    if ni > 0 and eq > 0: roe = (ni/eq)*100
            except: pass

        div_yield = safe(info.get('dividendYield', 0))
        if div_yield > 0 and div_yield < 1: div_yield = div_yield * 100
        if div_yield == 0:
            try:
                divs = stock.dividends
                if divs is not None and len(divs) > 0:
                    last = divs[divs.index > (divs.index[-1] - pd.Timedelta(days=365))]
                    td = safe(last.sum())
                    if td > 0: div_yield = (td/price)*100
            except: pass

        profit_growth = safe(info.get('earningsGrowth', 0))
        if profit_growth > 0 and profit_growth < 2: profit_growth = profit_growth * 100
        if profit_growth == 0:
            try:
                fin = stock.financials
                if fin is not None and not fin.empty and 'Net Income' in fin.index and len(fin.columns) >= 2:
                    c = safe(fin.loc['Net Income'].iloc[0]); p = safe(fin.loc['Net Income'].iloc[1])
                    if p != 0: profit_growth = ((c-p)/abs(p))*100
            except: pass

        pb = safe(info.get('priceToBook', 0))
        debt_equity = safe(info.get('debtToEquity', 0))
        if debt_equity > 0 and debt_equity < 5: debt_equity = debt_equity*100

        # MA200 ke liye chart API se history lo, agar na mile to momentum 0 nahi, 7 neutral do
        momentum = 7
        price_vs = "Unknown"
        try:
            hist = stock.history(period="1y")
            if len(hist) > 200:
                ma200 = hist['Close'].rolling(200).mean().iloc[-1]
                momentum = 15 if price > ma200 else 0
                price_vs = "Above" if price > ma200 else "Below"
        except: pass

        value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5 if pe > 0 else 10
        growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 0
        quality = 0
        if roe > 25: quality += 12
        elif roe > 18: quality += 10
        elif roe > 12: quality += 6
        elif roe > 0: quality += 3
        if debt_equity == 0:
            quality += 4
        elif debt_equity < 50: quality += 8
        elif debt_equity < 100: quality += 4

        dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 2
        total = value + growth + quality + dividend + momentum
        decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

        return {
            "Ticker": ticker.replace(".KA",""), "Price": round(price, 2),
            "P/E": round(pe, 2), "P/B": round(pb, 2), "ROE %": round(roe, 1),
            "Div Yield %": round(div_yield, 2), "Profit Growth %": round(profit_growth, 1),
            "Debt/Equity": round(debt_equity, 1),
            "Price vs 200DMA": price_vs,
            "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality,
            "Dividend (15)": dividend, "Momentum (15)": momentum,
            "Total Score /100": total, "Decision": decision
        }
    except Exception as e:
        return {"Ticker": ticker, "Decision": f"Error: {e}"}

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        t = sys.argv[1].upper().strip()
        if not t.endswith(".KA"): t = t + ".KA"
        print(get_score(t))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
