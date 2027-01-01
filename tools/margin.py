#!/usr/bin/env python3
"""순기여율 계산 게이트.

  python3 tools/margin.py --supply 18320 --sell 23220 --channel coupang
  python3 tools/margin.py --file data/candidates.json --channel smartstore --json

계산: (판매가 - 공급가 - 수수료 - 반품충당) / 판매가 * 100
수수료는 채널별(config/channels.json), 반품충당은 기본 3%(config/rules.json)이고 --return-pct 로 바꿀 수 있다.
판정: 10% 이상 PASS / 7.0~9.99%는 --automatable --low-cs-risk 를 둘 다 줬을 때만 TEST_OK / 그 밖은 NO_GO
종료 코드: 0 = 전부 PASS, 1 = PASS 아닌 후보 있음, 2 = 사용법/설정 오류
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    with open(os.path.join(ROOT, "config", name), encoding="utf-8") as f:
        return json.load(f)


def channel_fee(channels: dict, cid: str) -> float:
    for c in channels["channels"]:
        if c["id"] == cid:
            return float(c["fee_pct"])
    raise KeyError(f"채널 없음: {cid}")


def has_verified_sell(candidate: dict) -> bool:
    price = candidate.get("verified_sell")
    if isinstance(price, bool) or not isinstance(price, int) or price <= 0:
        return False
    if candidate.get("verified_sell_same_item") is not True:
        return False
    market = candidate.get("verified_sell_marketplace")
    allowed_hosts = {
        "naver_shopping": {"search.shopping.naver.com", "shopping.naver.com", "smartstore.naver.com"},
        "coupang": {"coupang.com", "www.coupang.com", "m.coupang.com"},
    }
    if market not in allowed_hosts:
        return False
    source = urlparse(str(candidate.get("verified_sell_source_url") or ""))
    try:
        port = source.port
        checked_text = str(candidate.get("verified_sell_checked_at") or "")
        checked = datetime.fromisoformat(checked_text.replace("Z", "+00:00"))
    except ValueError:
        return False
    if source.scheme != "https" or source.username or source.password or port not in (None, 443) or source.hostname not in allowed_hosts[market]:
        return False
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", checked_text):
        return False
    return checked.tzinfo is not None


def compute(supply: float, sell: float, fee_pct: float, return_pct: float) -> dict:
    if sell <= 0:
        raise ValueError("판매가는 0보다 커야 합니다")
    fee = round(sell * fee_pct / 100)
    reserve = round(sell * return_pct / 100)
    contrib = sell - supply - fee - reserve
    pct = contrib / sell * 100
    return {"supply": supply, "sell": sell, "fee_pct": fee_pct, "fee": fee,
            "return_pct": return_pct, "return_reserve": reserve,
            "contrib": contrib, "pct": round(pct, 2)}


def verdict(pct: float, rules: dict, automatable: bool = False, low_cs_risk: bool = False) -> str:
    """10% 이상 PASS, 7.0~9.99%는 자동화 가능 + CS 위험 낮음일 때만 TEST_OK, 7% 미만 NO_GO."""
    m = rules["margin"]
    if pct >= m["min_contrib_pct"]:
        return "PASS"
    if pct >= m["test_ok_min_pct"] and automatable and low_cs_risk:
        return "TEST_OK"
    return "NO_GO"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--supply", type=float)
    ap.add_argument("--sell", type=float)
    ap.add_argument("--file")
    ap.add_argument("--channel", default="coupang")
    ap.add_argument("--return-pct", type=float, default=None)
    ap.add_argument("--automatable", action="store_true", help="자동화 가능(재고·출고·문의 응대가 자동으로 돌아감)")
    ap.add_argument("--low-cs-risk", action="store_true", help="CS 위험 낮음(파손·사이즈·오배송 민원이 적음)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    try:
        rules = load("rules.json")
        channels = load("channels.json")
        fee = channel_fee(channels, a.channel)
    except Exception as exc:
        print(f"FAIL: 설정 오류 {exc}")
        return 2
    return_pct = a.return_pct if a.return_pct is not None else float(rules["margin"]["return_reserve_pct"])

    rows = []
    if a.file:
        with open(a.file, encoding="utf-8") as f:
            data = json.load(f)
        for c in data.get("candidates", []):
            if not has_verified_sell(c):
                rows.append({"id": c.get("id"), "name": c.get("name"), "status": "UNVERIFIED"})
                continue
            r = compute(float(c["supply"]), float(c["verified_sell"]), fee, return_pct)
            r["id"] = c.get("id")
            r["name"] = c.get("name")
            r["status"] = "VERIFIED"
            r["verdict"] = verdict(r["pct"], rules, a.automatable, a.low_cs_risk)
            rows.append(r)
    else:
        if a.supply is None or a.sell is None:
            print("FAIL: --supply/--sell 또는 --file 이 필요합니다")
            return 2
        r = compute(a.supply, a.sell, fee, return_pct)
        r["verdict"] = verdict(r["pct"], rules, a.automatable, a.low_cs_risk)
        rows.append(r)

    failed = [r for r in rows if r.get("verdict") != "PASS"]
    if a.json:
        print(json.dumps({"channel": a.channel, "return_pct": return_pct, "rows": rows}, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            name = r.get("name") or "후보"
            if r.get("status") == "UNVERIFIED":
                print(f"UNVERIFIED {name:<22} 시장가 검증 대기 · 점수 제외")
            else:
                print(f"{r['verdict']:<6} {name:<22} 예상 순기여율 {r['pct']:>6.2f}%  남는 금액 {r['contrib']:>8,}원")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
