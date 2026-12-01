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


def fetch_nasdaq_calendar(endpoint: str, date_str: str = "") -> dict:
    url = f"https://api.nasdaq.com/api/calendar/{endpoint}"
    if date_str:
        url += f"?date={date_str}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        res.raise_for_status()
        return res.json().get("data") or {}
    except Exception as e:
        print(f"[WARN] Fetch {endpoint} {date_str} failed: {e}")
        return {}


def parse_us_date(s: str) -> str:
    """将 Nasdaq 的 MM/DD/YYYY 转为 YYYY-MM-DD"""
    if not s or s == "N/A":
        return ""
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def main():
    with open("scripts/holidays.json", "r", encoding="utf-8") as f:
        holidays = json.load(f)

    events = {}
    today = datetime.now(timezone.utc).date()
    valid_dates = {(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(DAYS_AHEAD)}

    # 1. 按天抓取全市场分红 (Ex-Date)
    for d_str in sorted(valid_dates):
        div_data = fetch_nasdaq_calendar("dividends", d_str)
        div_rows = (div_data.get("calendar") or {}).get("rows") or []
        divs = []
        for r in div_rows:
            sym = (r.get("symbol") or "").strip()
            if not sym:
                continue
            divs.append({
                "s": sym,
                "n": (r.get("companyName") or "").strip(),
                "amt": r.get("dividend_Rate"),
                "pay": r.get("payment_Date") or ""
            })
        if divs:
            events.setdefault(d_str, {"dividends": [], "splits": []})["dividends"] = divs
        print(f"{d_str}: {len(divs)} dividends")
        time.sleep(0.4)

    # 2. 拆/合股只需请求 1 次，按 executionDate 精准分配到对应日期
    split_data = fetch_nasdaq_calendar("splits")
    split_rows = split_data.get("rows") or []
    split_count = 0
    for r in split_rows:
        sym = (r.get("symbol") or "").strip()
        exec_date = parse_us_date(r.get("executionDate") or "")
        if not sym or exec_date not in valid_dates:
            continue
        events.setdefault(exec_date, {"dividends": [], "splits": []})["splits"].append({
            "s": sym,
            "n": (r.get("name") or "").strip(),
            "ratio": r.get("ratio") or "",
            "pay": r.get("payableDate") or ""
        })
        split_count += 1
    print(f"Total matched splits in next {DAYS_AHEAD} days: {split_count}")

    os.makedirs("data", exist_ok=True)
    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "holidays": holidays,
        "events": dict(sorted(events.items())),
    }

    with open("data/market_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

    print("Saved data/market_data.json successfully.")


if __name__ == "__main__":
    main()