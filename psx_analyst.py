import yfinance as yf
import pandas as pd
import numpy as np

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

def get_score(ticker):
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="1y")
        if len(hist) == 0:
            return {"Ticker": ticker.replace(".KA",""), "Decision": "No Data - Yahoo Block"}

        # 1. PRICE - history se, info se nahi
        price = safe(hist['Close'].iloc[-1])

        # 2. P/E - info se, na mile to financials se
        info = {}
        try:
            info = stock.info
        except:
            info = {}
        pe = safe(info.get('trailingPE', 0))
        if pe == 0:
            try:
                fin = stock.financials
                if fin is not None and not fin.empty and 'Net Income' in fin.index and 'Basic EPS' in fin.index:
                    eps = safe(fin.loc['Basic EPS'].iloc[0])
                    if eps > 0:
                        pe = price / eps
            except:
                pass

        # 3. ROE - Balance Sheet + Financials se
        roe = safe(info.get('returnOnEquity', 0)) * 100 if safe(info.get('returnOnEquity', 0)) < 2 else safe(info.get('returnOnEquity', 0))
        if roe == 0:
            try:
                fin = stock.financials
                bal = stock.balance_sheet
                if fin is not None and bal is not None and not fin.empty and not bal.empty:
                    net_income = safe(fin.loc['Net Income'].iloc[0]) if 'Net Income' in fin.index else 0
                    # Equity ke alag naam ho sakte hain
                    equity = 0
                    for key in ['Total Stockholder Equity', 'Stockholders Equity', 'Total Equity']:
                        if key in bal.index:
                            equity = safe(bal.loc[key].iloc[0])
                            break
                    if net_income > 0 and equity > 0:
                        roe = (net_income / equity) * 100
            except:
                pass

        # 4. DIVIDEND YIELD - dividends history se
        div_yield = safe(info.get('dividendYield', 0))
        if div_yield > 0 and div_yield < 1:
            div_yield = div_yield * 100
        if div_yield == 0:
            try:
                divs = stock.dividends
                if divs is not None and len(divs) > 0:
                    last_1y = divs[divs.index > (divs.index[-1] - pd.Timedelta(days=365))]
                    total_div = safe(last_1y.sum())
                    if price > 0 and total_div > 0:
                        div_yield = (total_div / price) * 100
            except:
                pass

        # 5. PROFIT GROWTH - 2 saal ka Net Income compare
        profit_growth = safe(info.get('earningsGrowth', 0))
        if profit_growth > 0 and profit_growth < 2:
            profit_growth = profit_growth * 100
        if profit_growth == 0:
            try:
                fin = stock.financials
                if fin is not None and not fin.empty and 'Net Income' in fin.index and len(fin.columns) >= 2:
                    curr = safe(fin.loc['Net Income'].iloc[0])
                    prev = safe(fin.loc['Net Income'].iloc[1])
                    if prev != 0 and curr != 0:
                        profit_growth = ((curr - prev) / abs(prev)) * 100
            except:
                pass

        # 6. P/B + DEBT
        pb = safe(info.get('priceToBook', 0))
        debt_equity = safe(info.get('debtToEquity', 0))
        if debt_equity > 0 and debt_equity < 5:
            debt_equity = debt_equity * 100

        # 7. MOMENTUM - ab price sahi hai to ye bhi sahi hoga
        ma200 = hist['Close'].rolling(200).mean().iloc[-1] if len(hist) > 200 else price
        momentum = 15 if price > ma200 else 0

        value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5 if pe > 0 else 10
        growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 0
        quality = 0
        if roe > 25: quality += 12
        elif roe > 18: quality += 10
        elif roe > 12: quality += 6
        elif roe > 0: quality += 3
        if debt_equity < 50: quality += 8
        elif debt_equity < 100: quality += 4
        # Agar debt ka data hi nahi mila to 8 mat do, 4 do - taake fake score na bane
        if debt_equity == 0:
            quality = quality - 4  # upar wale 8 ko adjust karo

        dividend = 15 if div_yield > 8 else 12 if div_yield > 5 else 7 if div_yield > 2 else 2
        total = value + growth + quality + dividend + momentum

        decision = "STRONG BUY" if total >= 80 else "BUY" if total >= 60 else "HOLD" if total >= 40 else "SELL / AVOID"

        return {
            "Ticker": ticker.replace(".KA",""), "Price": round(price, 2),
            "P/E": round(pe, 2), "P/B": round(pb, 2), "ROE %": round(roe, 1),
            "Div Yield %": round(div_yield, 2), "Profit Growth %": round(profit_growth, 1),
            "Debt/Equity": round(debt_equity, 1),
            "Price vs 200DMA": "Above" if price > ma200 else "Below",
            "Value (25)": value, "Growth (25)": growth, "Quality (20)": quality,
            "Dividend (15)": dividend, "Momentum (15)": momentum,
            "Total Score /100": total, "Decision": decision
        }
    except Exception as e:
        return {"Ticker": ticker, "Decision": f"Error: {e}"}

def check_single(ticker_input):
    t = ticker_input.upper().strip()
    if not t.endswith(".KA"): t = t + ".KA"
    return get_score(t)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(check_single(sys.argv[1]))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
