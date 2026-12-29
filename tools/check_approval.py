#!/usr/bin/env python3
"""승인 기록 JSON이 규칙(파일 이름·필수 항목)에 맞는지 검사한다.

  python3 tools/check_approval.py approval_ap22_승인_20261229-2130.json

파일 이름 규칙: approval_<후보ID>_<승인|반려>_<YYYYMMDD-HHMM>.json
종료 코드: 0 = 통과, 1 = 규칙 위반, 2 = 사용법 오류
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME_RE = re.compile(r"^approval_(?P<cid>[a-z0-9][a-z0-9_-]*)_(?P<action>승인|반려)_(?P<ts>\d{8}-\d{4})\.json$")


def required_fields() -> list[str]:
    with open(os.path.join(ROOT, "config", "rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    return rules["approval"]["required_fields"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    a = ap.parse_args()
    if not os.path.exists(a.path):
        print(f"FAIL: 파일 없음 {a.path}")
        return 2
    name = os.path.basename(a.path)
    with open(a.path, encoding="utf-8") as f:
        try:
            rec = json.load(f)
        except Exception as exc:
            print(f"FAIL: JSON 아님 ({exc})")
            return 1

    problems = []
    m = NAME_RE.match(name)
    if not m:
        problems.append("파일 이름 형식 위반: approval_<후보ID>_<승인|반려>_<YYYYMMDD-HHMM>.json")
    for key in required_fields():
        if key == "memo":  # memo 는 반려일 때만 필수(아래에서 따로 본다)
            continue
        if rec.get(key) in (None, ""):
            problems.append(f"{key} 없음")
    if rec.get("action") not in ("승인", "반려"):
        problems.append("action 은 승인 또는 반려")
    if rec.get("action") == "반려" and not str(rec.get("memo", "")).strip():
        problems.append("반려인데 memo 없음")
    if m and rec.get("candidate_id") and m.group("cid") != rec["candidate_id"]:
        problems.append(f"파일 이름의 후보ID({m.group('cid')})와 기록({rec['candidate_id']})이 다름")
    if m and rec.get("action") and m.group("action") != rec["action"]:
        problems.append("파일 이름의 판정과 기록의 action 이 다름")

    if problems:
        print(f"FAIL: {len(problems)}건")
        for p in problems:
            print("  -", p)
        return 1
    print("PASS: 승인 기록 규칙 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
