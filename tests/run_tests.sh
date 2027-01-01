#!/usr/bin/env bash
# 소싱앱: 마진 계산·키/개인정보 스캔·승인 기록 규칙·PWA 파일 확인
set -u
cd "$(dirname "$0")/.."
fail=0
check() { if [ "$2" = "$3" ]; then echo "  OK   $1 (exit $3)"; else echo "  FAIL $1 (기대 $2, 실제 $3)"; fail=$((fail+1)); fi; }

echo "[0] 실측 판매가 provenance gate"
python3 tests/test_verified_sell.py || { echo "  FAIL verified_sell Python tests"; fail=$((fail+1)); }
node tests/test_verified_sell.js || { echo "  FAIL verified_sell UI tests"; fail=$((fail+1)); }

echo "[1] 설정에서 화면 데이터 만들기"
python3 tools/build_data.py >/dev/null; check "build_data" 0 $?
[ -f app/data/config.js ] && [ -f app/data/candidates.js ] && echo "  OK   데이터 파일 있음" || { echo "  FAIL 데이터 파일 없음"; fail=$((fail+1)); }

echo "[2] 마진 계산 (채널별 수수료)"
python3 tools/margin.py --supply 18320 --sell 23220 --channel coupang >/dev/null; check "쿠팡 AP22 7.3% (10% 미만)" 1 $?
python3 tools/margin.py --supply 18320 --sell 23220 --channel smartstore >/dev/null; check "스마트스토어 같은 값은 통과" 0 $?
python3 tools/margin.py --supply 11550 --sell 15900 --channel coupang >/dev/null; check "묶음은 쿠팡도 통과" 0 $?
python3 tools/margin.py --supply 18320 --sell 23220 --channel coupang --return-pct 0 >/dev/null; check "반품충당 0%로 바꾸면 통과" 0 $?
python3 tools/margin.py --file data/candidates.json --channel coupang >/dev/null; check "후보 파일 전체(미달 포함)" 1 $?
out=$(python3 tools/margin.py --file data/candidates.json --channel coupang --json); rc=$?
check "미검증 후보 파일 제외" 1 $rc
echo "$out" | grep -q '"status": "UNVERIFIED"' && echo "  OK   미검증 상태 표시" || { echo "  FAIL 미검증 상태 표시 없음"; fail=$((fail+1)); }
echo "$out" | grep -q '"pct"' && { echo "  FAIL 미검증 순기여율 출력"; fail=$((fail+1)); } || echo "  OK   미검증 순기여율 미출력"
# 7.0~9.99% 구간: 두 조건을 다 만족할 때만 TEST_OK
python3 tools/margin.py --supply 19500 --sell 25000 --channel coupang --automatable --low-cs-risk >/dev/null; check "8.2% 두 조건 충족 → TEST_OK(종료 1)" 1 $?
python3 tools/margin.py --supply 19500 --sell 25000 --channel coupang --automatable >/dev/null; check "8.2% 조건 하나만 → NO_GO(종료 1)" 1 $?
out=$(python3 tools/margin.py --supply 19500 --sell 25000 --channel coupang --automatable --low-cs-risk); echo "$out" | grep -q TEST_OK && echo "  OK   TEST_OK 표시" || { echo "  FAIL TEST_OK 표시 안 됨"; fail=$((fail+1)); }
out=$(python3 tools/margin.py --supply 19500 --sell 25000 --channel coupang); echo "$out" | grep -q NO_GO && echo "  OK   조건 없으면 NO_GO" || { echo "  FAIL NO_GO 아님"; fail=$((fail+1)); }

echo "[3] 개인정보·키 스캔"
cat > /tmp/_sp.json <<'J'
{"patterns":[{"name":"테스트_전화","pattern":"010-?1234-?5678"}]}
J
python3 tools/check_privacy.py --private /tmp/_sp.json --text "연락처 010-1234-5678" >/dev/null; check "전화번호 차단" 1 $?
python3 tools/check_privacy.py --private /tmp/_sp.json --text "연락처 010-9999-9999" >/dev/null; check "다른 번호 통과" 0 $?
# 픽스처는 런타임에 만든다(이 파일 자체가 키 패턴에 걸리지 않게)
k1="DOMEGGOOK""_OPENAPI_KEY=abcd1234efgh"
python3 tools/check_privacy.py --keys-only --text "$k1" >/dev/null; check "키 값 노출 차단" 1 $?
k2="ghp_""ABCDEFGHIJKLMNOPQRSTUVWX"
python3 tools/check_privacy.py --keys-only --text "$k2" >/dev/null; check "깃허브 토큰 차단" 1 $?
k3="DOMEGGOOK""_OPENAPI_KEY 환경변수에서 읽습니다"
python3 tools/check_privacy.py --keys-only --text "$k3" >/dev/null; check "환경변수 이름만 언급은 통과" 0 $?

echo "[4] 수집기는 키 없이 멈춘다"
( unset DOMEGGOOK_OPENAPI_KEY; python3 tools/collect_domeggook.py --dry-run >/dev/null ); check "키 없으면 exit 2" 2 $?
# 환경변수 이름을 런타임에 만든다(이 파일 자체가 키 패턴에 걸리지 않게)
kname="DOMEGGOOK""_OPENAPI_KEY"
out=$(env "$kname=test-key-1234" python3 tools/collect_domeggook.py --dry-run); rc=$?
check "가짜 키 dry-run" 0 $rc
echo "$out" | grep -q 'test-key-1234' && { echo "  FAIL 키가 출력에 나옴"; fail=$((fail+1)); } || echo "  OK   키를 출력하지 않음"

echo "[5] 승인 기록 규칙"
cat > "/tmp/approval_ap22_승인_20261229-2130.json" <<'J'
{"candidate":"서랍 수납함 AP22","candidate_id":"ap22","action":"승인","memo":"","channel":"coupang","margin_pct":7.3,"supply_price":18320,"sell_price":23220,"actor":"대표님","at":"2026-12-29 21:30"}
J
python3 tools/check_approval.py "/tmp/approval_ap22_승인_20261229-2130.json" >/dev/null; check "규칙에 맞는 기록" 0 $?
cp "/tmp/approval_ap22_승인_20261229-2130.json" /tmp/wrong_name.json
python3 tools/check_approval.py /tmp/wrong_name.json >/dev/null; check "이름 규칙 위반" 1 $?

echo "[6] PWA 파일"
for f in app/manifest.webmanifest app/sw.js app/icons/icon-192.png app/icons/icon-512.png; do
  [ -f "$f" ] && echo "  OK   $f" || { echo "  FAIL $f 없음"; fail=$((fail+1)); }
done
python3 - <<'PY'
import json,sys
m=json.load(open('app/manifest.webmanifest',encoding='utf-8'))
ok = m.get('start_url') and m.get('scope') and len(m.get('icons',[]))>=2
print("  OK   manifest start_url/scope/icons" if ok else "  FAIL manifest 항목 부족")
sys.exit(0 if ok else 1)
PY
[ $? -eq 0 ] || fail=$((fail+1))

echo "[7] 저장소 전체 키 스캔"
python3 tools/check_privacy.py --keys-only $(find . -type f \( -name '*.py' -o -name '*.js' -o -name '*.json' -o -name '*.html' -o -name '*.md' -o -name '*.sh' -o -name '*.webmanifest' \) -not -path './data/raw/*') >/dev/null; check "키 0건" 0 $?

echo
if [ "$fail" -eq 0 ]; then echo "전체 통과"; exit 0; else echo "실패 $fail 건"; exit 1; fi
