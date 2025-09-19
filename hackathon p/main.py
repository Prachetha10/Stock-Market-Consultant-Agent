from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import uvicorn
import pandas as pd
from pathlib import Path
from rec_engine import generate_recommendations
from fastapi import Query
from fastapi.responses import JSONResponse
import openai

openai.api_key = "YOUR_OPENAI_API_KEY"
app = FastAPI(title="Stock Consultant Agent")

# Templates folder
templates = Jinja2Templates(directory="templates")

# --- Load dataset for Best/Avg/Low ---
file_path = Path("mock_prices.csv")
df = pd.read_csv(file_path)

best_price = df["Close"].max()
avg_price = df["Close"].mean()
low_price = df["Close"].min()

# --- Sample portfolio for demo ---
sample_portfolio = pd.DataFrame([
    {"ticker": "TCS",   "qty": 10, "avg_price": 3000.0, "current_price": 3900.0, "pe": 28.0, "sector": "IT",   "fundamentals_ok": True,  "change_7d_pct": 2.0},
    {"ticker": "INFY",  "qty": 20, "avg_price": 1200.0, "current_price": 1164.0, "pe": 25.0, "sector": "IT",   "fundamentals_ok": True,  "change_7d_pct": -1.0},
    {"ticker": "ABCHEM","qty": 50, "avg_price": 150.0,  "current_price": 130.0,  "pe": 45.0, "sector": "Chem", "fundamentals_ok": False, "change_7d_pct": -6.5},
    {"ticker": "SMALL", "qty": 5,  "avg_price": 100.0,  "current_price": 98.0,   "pe": 12.0, "sector": "FMCG", "fundamentals_ok": True,  "change_7d_pct": -0.5},
])

sector_avg = {"IT": 21.5, "Chem": 30.0, "FMCG": 22.0}
prefs = {"min_holding_pct": 2.0, "allow_rebalancing": True}

recommendations = generate_recommendations(sample_portfolio, sector_avg_pe=sector_avg, user_prefs=prefs)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "best": round(best_price, 2),
            "avg": round(avg_price, 2),
            "low": round(low_price, 2),
            "recs": recommendations
        },
    )


@app.get("/stocks", response_class=HTMLResponse)
async def show_all_stocks(request: Request):
    data = df.to_dict(orient="records")  # full dataset from mock_prices.csv
    return templates.TemplateResponse(
        "stocks.html",
        {"request": request, "stocks": data}
    )
@app.get("/analyzer", response_class=HTMLResponse)
async def analyzer(request: Request):
    return templates.TemplateResponse(
        "analyzer.html",
        {"request": request}
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=0)
