# sourcing-app

위탁판매(스마트스토어·쿠팡) 소싱 파이프라인 웹 앱입니다. 정적 파일만으로 돌고, 설치형(PWA)으로도 씁니다.

- 화면: https://carpentersyoung.github.io/sourcing-app/
- 마진 판정: 10% 이상 PASS · 7.0~9.99%는 자동화 가능 + CS 위험 낮음일 때만 TEST_OK · 그 밖은 NO_GO
- 시장가 점수: 동일 상품 네이버 쇼핑/쿠팡 최저가, `verified_sell`, `verified_sell_marketplace`, `verified_sell_source_url`, `verified_sell_same_item=true`, `verified_sell_checked_at`을 모두 확인한 후보만 계산합니다. 나머지는 검증 대기이며 판매가와 순기여 점수를 표시하지 않습니다.
- 배송비: 유료(구매자 부담) 기본. 무료배송 시험은 반품률 1% 미만 확인 품목만.
- 수집기: `tools/collect_domeggook.py` — 읽기 전용, 키는 환경변수 `DOMEGGOOK_OPENAPI_KEY` 로만. 저장소·문서에 키를 두지 않습니다.
- 개인정보 차단 목록(`config/privacy.private.json`)은 각자 로컬에만 둡니다.

구조는 `config/`(규칙·채널·단계) + `app/`(정적 화면·PWA) + `tools/`(빌드·계산·스캔·수집) + `tests/` 입니다. 테스트: `bash tests/run_tests.sh`
