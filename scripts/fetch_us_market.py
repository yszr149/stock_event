import json
import os
import time
from datetime import datetime, timedelta, timezone
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.nasdaq.com",
    "Referer": "https://www.nasdaq.com/",
}

DAYS_AHEAD = 14


def fetch_nasdaq_calendar(endpoint: str, date_str: str) -> dict:
    url = f"https://api.nasdaq.com/api/calendar/{endpoint}?date={date_str}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
        payload = res.json()
        return payload.get("data") or {}
    except Exception as e:
        print(f"[WARN] Fetch {endpoint} {date_str} failed: {e}")
        return {}


def main():
    with open("scripts/holidays.json", "r", encoding="utf-8") as f:
        holidays = json.load(f)

    events = {}
    today = datetime.now(timezone.utc).date()

    for i in range(DAYS_AHEAD):
        d_str = (today + timedelta(days=i)).strftime("%Y-%m-%d")
        day_data = {"dividends": [], "splits": []}

        # 1. Dividends (Ex-Date)
        div_data = fetch_nasdaq_calendar("dividends", d_str)
        div_rows = (div_data.get("calendar") or {}).get("rows") or []
        for r in div_rows:
            sym = (r.get("symbol") or "").strip()
            if not sym:
                continue
            day_data["dividends"].append({
                "s": sym,
                "n": (r.get("companyName") or "").strip(),
                "amt": r.get("dividend_Rate"),
                "pay": r.get("payment_Date") or ""
            })

        time.sleep(0.4)

        # 2. Splits / Reverse Splits
        split_data = fetch_nasdaq_calendar("splits", d_str)
        split_rows = split_data.get("rows") or []
        for r in split_rows:
            sym = (r.get("symbol") or "").strip()
            if not sym:
                continue
            day_data["splits"].append({
                "s": sym,
                "n": (r.get("name") or "").strip(),
                "ratio": r.get("ratio") or "",
                "pay": r.get("payableDate") or ""
            })

        if day_data["dividends"] or day_data["splits"]:
            events[d_str] = day_data

        print(f"{d_str}: {len(day_data['dividends'])} dividends, {len(day_data['splits'])} splits")
        time.sleep(0.4)

    os.makedirs("data", exist_ok=True)
    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "holidays": holidays,
        "events": events,
    }

    with open("data/market_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

    print("Saved data/market_data.json successfully.")


if __name__ == "__main__":
    main()
