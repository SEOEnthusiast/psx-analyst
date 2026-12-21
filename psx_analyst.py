import yfinance as yf
import pandas as pd

KMI30_TOP20 = [
    "LUCK.KA", "MEBL.KA", "OGDC.KA", "PPL.KA", "MARI.KA",
    "ENGRO.KA", "FFC.KA", "HUBC.KA", "SYS.KA", "UBL.KA",
    "MCB.KA", "BAFL.KA", "PSO.KA", "NML.KA", "MLCF.KA",
    "CHCC.KA", "FCCL.KA", "SEARL.KA", "GLAXO.KA", "TRG.KA"
]

def get_score(ticker):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        hist = stock.history(period="1y")
        price = info.get('currentPrice', 0)
        pe = info.get('trailingPE', 0) or 0
        pb = info.get('priceToBook', 0) or 0
        roe = (info.get('returnOnEquity', 0) or 0) * 100
        div_yield = (info.get('dividendYield', 0) or 0) * 100
        profit_growth = (info.get('earningsGrowth', 0) or 0) * 100
        debt_equity = info.get('debtToEquity', 0) or 0
        ma200 = hist['Close'].rolling(200).mean().iloc[-1] if len(hist) > 200 else price
        momentum = 15 if price > ma200 else 0

        value = 25 if 0 < pe < 7 else 18 if pe < 10 else 10 if pe < 15 else 5
        growth = 25 if profit_growth > 20 else 18 if profit_growth > 10 else 10 if profit_growth > 0 else 0
        quality = 0
        if roe > 25: quality += 12
        elif roe > 18: quality += 10
        elif roe > 12: quality += 6
        if debt_equity < 50: quality += 8
        elif debt_equity < 100: quality += 4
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
    # Agar tum command me ticker doge to single mode, warna weekly mode
    if len(sys.argv) > 1:
        print(check_single(sys.argv[1]))
    else:
        results = [get_score(t) for t in KMI30_TOP20]
        df = pd.DataFrame(results).sort_values(by="Total Score /100", ascending=False)
        df.to_csv("PSX_Weekly_Score.csv", index=False)
        print(df.to_string(index=False))
