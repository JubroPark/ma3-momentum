"""fetch_eod.fetch_mcap_rankings_or_prev() 폴백 검증 (실행: python3 scripts/test_mcap_fallback.py)."""
from unittest.mock import patch

import fetch_eod

PREV = {"as_of": "2026-12-04", "rank1_ticker": "AAPL", "items": [{"ticker": "AAPL"}, {"ticker": "MSFT"}]}


def _fail():
    raise RuntimeError("companiesmarketcap.com 스크래핑 실패")


# 성공: 그대로 반환, stale=False
with patch.object(fetch_eod, "fetch_mcap_rankings", return_value=([{"ticker": "NVDA"}], "NVDA")):
    assert fetch_eod.fetch_mcap_rankings_or_prev(PREV) == ([{"ticker": "NVDA"}], "NVDA", False)

# 실패 + 직전 순위 있음: 직전 순위 재사용, stale=True
with patch.object(fetch_eod, "fetch_mcap_rankings", side_effect=_fail):
    assert fetch_eod.fetch_mcap_rankings_or_prev(PREV) == (PREV["items"], "AAPL", True)

# 실패 + 직전 순위 없음: 그대로 실패
with patch.object(fetch_eod, "fetch_mcap_rankings", side_effect=_fail):
    try:
        fetch_eod.fetch_mcap_rankings_or_prev({})
        raise AssertionError("직전 순위 없으면 실패해야 함")
    except RuntimeError:
        pass

print("OK — mcap rankings fallback passed")
