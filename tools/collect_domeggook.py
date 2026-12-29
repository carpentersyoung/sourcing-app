#!/usr/bin/env python3
"""도매매 Open API 읽기 전용 수집기.

원칙
- 키는 환경변수 DOMEGGOOK_OPENAPI_KEY 에서만 읽는다. 코드·설정·문서·출력 어디에도 쓰지 않는다.
- 읽기(GET)만 한다. 등록·수정·주문 같은 쓰기 호출은 넣지 않는다.
- 키가 없으면 아무 것도 하지 않고 exit 2 로 멈춘다.
- 응답 원본은 data/raw/ 에 저장하고, 후보 표로 바꾸는 일은 따로 한다(응답 항목 이름이 아직 검증되지 않았다).

사용
  python3 tools/collect_domeggook.py --dry-run
  DOMEGGOOK_OPENAPI_KEY=... python3 tools/collect_domeggook.py --endpoint 'https://.../item/list' --query '서랍 수납함'

종료 코드: 0 = 정상, 1 = 수집 실패, 2 = 키 없음/사용법 오류
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY_ENV = "DOMEGGOOK_OPENAPI_KEY"


def now_kst() -> str:
    tz = datetime.timezone(datetime.timedelta(hours=9))
    return datetime.datetime.now(tz).isoformat(timespec="seconds")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default=None, help="실제 API 주소. 아직 검증되지 않아 직접 지정해야 한다.")
    ap.add_argument("--query", default=None, help="검색어(예: 서랍 수납함)")
    ap.add_argument("--max-items", type=int, default=50)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "data", "raw"))
    ap.add_argument("--dry-run", action="store_true", help="키 확인과 요청 계획만 보여 주고 네트워크를 쓰지 않는다")
    a = ap.parse_args()

    key = os.environ.get(KEY_ENV)
    if not key:
        print(f"BLOCKED: 환경변수 {KEY_ENV} 가 없습니다.")
        print("  키는 이 저장소·드라이브·메일에 두지 않습니다. 셸에서만 넣고 실행하세요.")
        print(f"  예: {KEY_ENV}=... python3 tools/collect_domeggook.py --endpoint '<주소>' --query '<검색어>'")
        return 2

    if a.dry_run:
        print("[dry-run] 키가 환경변수에 있습니다(값은 출력하지 않습니다).")
        print(f"[dry-run] 요청 계획: GET {a.endpoint or '<endpoint 미지정>'} ?query={a.query or '<검색어 미지정>'} (읽기 전용, 최대 {a.max_items}건)")
        print("[dry-run] 네트워크를 쓰지 않았습니다. 응답 저장 위치:", os.path.relpath(a.out_dir, ROOT))
        return 0

    if not a.endpoint or not a.query:
        print("FAIL: --endpoint 와 --query 가 필요합니다. API 규격이 아직 검증되지 않아 기본값을 두지 않았습니다.")
        return 2

    params = {"key": key, "query": a.query, "limit": str(a.max_items)}
    url = a.endpoint + ("&" if "?" in a.endpoint else "?") + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "sourcing-app/0.2"})
        with urllib.request.urlopen(req, timeout=20) as res:
            body = res.read().decode("utf-8", "replace")
    except Exception as exc:
        # 예외 메시지에 키가 섞이지 않도록 주소는 지운다
        msg = str(exc).replace(key, "***")
        print(f"FAIL: 수집 실패 ({msg})")
        return 1

    os.makedirs(a.out_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(a.out_dir, f"collect_{stamp}.json")
    safe = body.replace(key, "***")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"collected_at": now_kst(), "endpoint": a.endpoint, "query": a.query,
                   "max_items": a.max_items, "raw": safe}, f, ensure_ascii=False, indent=1)
    print(f"OK: {os.path.relpath(path, ROOT)} 에 저장했습니다. 키는 저장하지 않았습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
