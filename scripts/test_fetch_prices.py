"""fetch_prices.py 검증 (실행: python3 scripts/test_fetch_prices.py). 네트워크 없이 스텁으로 실행."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

import fetch_prices as fp

NAN = float("nan")


def _df(dates, opens, closes, divs=None):
    n = len(dates)
    return pd.DataFrame(
        {"Open": opens, "Close": closes, "Dividends": divs or [0.0] * n, "Stock Splits": [0.0] * n},
        index=pd.to_datetime(dates).tz_localize("America/New_York"),
    )


def _ny(*args):
    return datetime(*args, tzinfo=ZoneInfo("America/New_York"))


def test_rows_drop_nan_and_keep_dividend():
    rows = fp.to_rows(_df(["2026-12-24", "2026-12-28"], [1.0, NAN], [2.0, 3.0], [0.15, 0.0]))
    assert rows == {"2026-12-24": {"date": "2026-12-24", "open": 1.0, "close": 2.0, "dividend": 0.15, "split": 0.0}}


def test_intraday_session_is_excluded():
    rows = fp.to_rows(_df(["2026-12-24", "2026-12-28"], [1.0, 1.0], [2.0, 3.0]))
    assert fp.closed_sessions(rows, _ny(2026, 12, 28, 11, 0)) == ["2026-12-24"]
    assert fp.closed_sessions(rows, _ny(2026, 12, 28, 17, 0)) == ["2026-12-24", "2026-12-28"]
    assert fp.closed_sessions(rows, _ny(2026, 12, 29, 2, 0)) == ["2026-12-24", "2026-12-28"]


def test_missing_day_is_refetched_then_falls_back_to_previous_file():
    sessions = ["2026-12-23", "2026-12-24", "2026-12-28"]
    got = fp.to_rows(_df(["2026-12-24"], [1.0], [2.0]))
    old = [{"date": "2026-12-23", "open": 8.0, "close": 9.0, "dividend": 0.0, "split": 0.0}]
    calls = []

    def refetch(symbol, day):
        calls.append((symbol, day))
        return fp.to_rows(_df([day], [5.0], [6.0])) if day == "2026-12-28" else {}

    rows = fp.fill_rows("PLTR", got, sessions, old, refetch)
    assert [(r["date"], r["close"]) for r in rows] == [("2026-12-23", 9.0), ("2026-12-24", 2.0), ("2026-12-28", 6.0)]
    assert calls == [("PLTR", "2026-12-23"), ("PLTR", "2026-12-28")]


def test_unavailable_day_is_omitted_not_guessed():
    rows = fp.fill_rows("X", {}, ["2026-12-28"], [], lambda s, d: {})
    assert rows == []


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
