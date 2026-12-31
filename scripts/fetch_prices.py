"""
모니터링 전달용 일봉 — fetch_momentum.py 이후 실행. 출력: prices.json

외부 전략 비교 모니터링이 Yahoo를 직접 호출하면 429로 차단돼(2026-12-26~) 이 파일을 대신 읽는다.
최근 5거래일만 매일 덮어씀(누적 기록 아님). 가격은 배당 미조정 원시 시가·종가.
확보 못 한 날짜는 추정하지 않고 생략한다.
"""
import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf

DATA = Path(__file__).parent.parent / "app/public/data"
CALENDAR = "^IXIC"         # 거래일 기준. 주식·ETF는 최신 거래일이 빠져 올 때가 있어(12-30·31) 지수로 판정
ETFS = ["QQQ", "SPY"]
SESSIONS = 5
CLOSE_HOUR = 16            # 뉴욕 정규장 마감


def to_rows(hist) -> dict:
    """{날짜: 행}. 시가·종가가 NaN인 행은 제외."""
    rows = {}
    for ts, r in hist.iterrows():
        o, c = float(r["Open"]), float(r["Close"])
        if math.isnan(o) or math.isnan(c):
            continue
        day = ts.date().isoformat()
        rows[day] = {"date": day, "open": round(o, 6), "close": round(c, 6),
                     "dividend": _num(r.get("Dividends")), "split": _num(r.get("Stock Splits"))}
    return rows


def _num(v) -> float:
    return 0.0 if v is None or math.isnan(v) else float(v)


def closed_sessions(rows: dict, now_ny: datetime) -> list:
    """마감된 최근 거래일. 장중 수동 실행 시 당일 미확정 봉은 제외."""
    today = now_ny.date().isoformat()
    return [d for d in sorted(rows) if d < today or (d == today and now_ny.hour >= CLOSE_HOUR)][-SESSIONS:]


def refetch_day(symbol: str, day: str) -> dict:
    """빠진 날짜만 단독 재조회 — 구간 조회 시 최신 행이 NaN/누락되는 yfinance 문제 우회."""
    start = date.fromisoformat(day)
    try:
        return to_rows(yf.Ticker(symbol).history(start=start, end=start + timedelta(days=1), auto_adjust=False))
    except Exception as e:
        print(f"  [경고] {symbol} {day} 재조회 실패: {e}")
        return {}


def fill_rows(symbol: str, got: dict, sessions: list, previous: list, refetch=refetch_day) -> list:
    """거래일별 행. 조회값 → 단독 재조회 → 직전 파일 순, 모두 없으면 생략."""
    old = {r["date"]: r for r in previous}
    rows = (got.get(d) or refetch(symbol, d).get(d) or old.get(d) for d in sessions)
    return [r for r in rows if r]


def fetch_rows(symbol: str) -> dict:
    try:
        return to_rows(yf.Ticker(symbol).history(period="10d", auto_adjust=False))
    except Exception as e:
        print(f"  [경고] {symbol} 조회 실패: {e}")
        return {}


def main():
    positions = json.loads((DATA / "positions.json").read_text(encoding="utf-8"))
    out = DATA / "prices.json"
    old_file = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    previous = old_file.get("prices", {})

    sessions = closed_sessions(fetch_rows(CALENDAR), datetime.now(ZoneInfo("America/New_York")))
    if not sessions:
        sys.exit(f"[오류] {CALENDAR} 거래일 조회 실패 — prices.json 유지")
    if sessions[-1] < old_file.get("as_of", ""):
        sys.exit(f"[오류] 거래일 역행({old_file['as_of']} → {sessions[-1]}) — prices.json 유지")

    symbols = list(dict.fromkeys(ETFS + [i["symbol"] for i in positions["items"]]))
    prices = {s: fill_rows(s, fetch_rows(s), sessions, previous.get(s, [])) for s in symbols}
    missing = [s for s, rows in prices.items() if not rows or rows[-1]["date"] != sessions[-1]]
    if len(missing) > len(symbols) / 2:
        sys.exit(f"[오류] {len(missing)}/{len(symbols)}종목 최신 종가 누락 — prices.json 유지")

    out.write_text(json.dumps({
        "as_of": sessions[-1],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sessions": sessions,
        "missing": missing,
        "prices": prices,
    }, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    print(f"✓ prices.json {sessions[-1]} · {len(symbols)}종목 · 누락 {missing}")


if __name__ == "__main__":
    main()
