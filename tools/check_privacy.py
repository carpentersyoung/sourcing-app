#!/usr/bin/env python3
"""개인정보 + API 키 차단 게이트.

- 개인정보(실명·전화·주소·개인 메일·학교): config/privacy.private.json 목록으로 검사한다.
  그 파일이 없으면 통과시키지 않는다(exit 2). 목록은 각자 로컬에만 둔다.
- API 키: 목록이 아니라 코드에 있는 일반 패턴으로 검사한다(환경변수 이름에 값이 붙은 형태, 알려진 토큰 접두사, 긴 무작위 문자열).
  키는 어디에도 두면 안 되므로 목록 없이도 막는다.

사용:
  python3 tools/check_privacy.py <file> [file ...]
  python3 tools/check_privacy.py --text "검사할 문장"
  python3 tools/check_privacy.py --keys-only <file>   (개인정보 목록 없이 키만 검사)

종료 코드: 0 = 위반 0건, 1 = 위반 있음, 2 = 비공개 목록 없음/사용법 오류
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIVATE = os.path.join(ROOT, "config", "privacy.private.json")
EXAMPLE = os.path.join(ROOT, "config", "privacy.example.json")

# 값은 출력하지 않는다. 어떤 종류가 걸렸는지만 남긴다.
KEY_PATTERNS = [
    ("환경변수_키_값", re.compile(r"DOMEGGOOK_OPENAPI_KEY\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{8,}")),
    ("깃허브_토큰", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("오픈AI_키", re.compile(r"\bsk-[A-Za-z0-9]{20,}")),
    ("AWS_키", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    # 커밋 해시(40자리 16진수)는 키가 아니므로 제외한다
    ("긴_무작위_문자열", re.compile(r"\b(?![0-9a-fA-F]{40}\b)[A-Za-z0-9]{32,}\b")),
]


def load_patterns(path: str) -> list[tuple[str, re.Pattern]]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = []
    for item in data.get("patterns", []):
        name, pat = item.get("name") or "unnamed", item.get("pattern")
        if pat:
            out.append((name, re.compile(pat, re.IGNORECASE)))
    return out


def scan(label: str, text: str, pats, keys_only: bool = False) -> list[str]:
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, rx in KEY_PATTERNS:
            target = line
            if name == "긴_무작위_문자열":
                target = re.sub(
                    r'("thumb"\s*:\s*")https?://(?:211\.43\.195\.137|(?:[a-z0-9-]+\.)*domeggook\.com)/[^" ]*(")',
                    r"\1<validated-public-thumbnail>\2",
                    line,
                    flags=re.IGNORECASE,
                )
            if rx.search(target):
                hits.append(f"{label}:{lineno} [키의심:{name}]")
        if keys_only:
            continue
        for name, rx in pats:
            if rx.search(line):
                hits.append(f"{label}:{lineno} [개인정보:{name}]")
    return hits


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--text", default=None)
    ap.add_argument("--private", default=PRIVATE)
    ap.add_argument("--keys-only", action="store_true")
    a = ap.parse_args()

    pats = []
    if not a.keys_only:
        if not os.path.exists(a.private):
            print(f"BLOCKED: {os.path.relpath(a.private, ROOT)} 이 없습니다.")
            print(f"  예시 파일: {os.path.relpath(EXAMPLE, ROOT)}")
            print("  비공개 목록은 저장소·드라이브에 올리지 말고 각자 로컬에 둡니다.")
            return 2
        pats = load_patterns(a.private)
        if not pats:
            print("BLOCKED: 비공개 목록이 비어 있습니다.")
            return 2

    hits: list[str] = []
    if a.text is not None:
        hits += scan("<text>", a.text, pats, a.keys_only)
    for path in a.files:
        if not os.path.exists(path):
            print(f"BLOCKED: 파일 없음 {path}")
            return 2
        with open(path, encoding="utf-8", errors="ignore") as f:
            hits += scan(os.path.basename(path), f.read(), pats, a.keys_only)

    if hits:
        print(f"FAIL: 의심 {len(hits)}건")
        for h in hits[:30]:
            print("  -", h)
        return 1
    print(f"PASS: 위반 0건 ({len(a.files)}개 파일)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
