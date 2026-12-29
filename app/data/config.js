window.APP_CONFIG = {
 "rules": {
  "version": "0.3.2",
  "margin": {
   "min_contrib_pct": 10.0,
   "test_ok_min_pct": 7.0,
   "no_go_below_pct": 7.0,
   "return_reserve_pct": 3.0,
   "return_reserve_editable": true,
   "shipping": "유료(구매자 부담) 기본",
   "free_shipping": {
    "enabled": false,
    "condition": "반품률 1% 미만이 확인된 품목만 나중에 시험",
    "note": "지금은 무료배송 테스트를 켜지 않는다."
   },
   "formula": "(판매가 - 공급가 - 수수료 - 반품충당) / 판매가 * 100",
   "verdict": {
    "pass": 10.0,
    "test_ok": {
     "range": [
      7.0,
      9.99
     ],
     "conditions": [
      "자동화 가능",
      "CS 위험 낮음"
     ],
     "note": "두 조건을 모두 만족할 때만 TEST_OK. 하나라도 아니면 NO_GO."
    },
    "no_go": {
     "below": 7.0
    }
   }
  },
  "filters": {
   "note": "수집 단계에서 아래를 하나라도 어기면 후보에서 제외한다.",
   "items": [
    "비식품",
    "비파손",
    "규격/치수 고정",
    "재고 100개 이상",
    "MOQ 1",
    "이미지 사용 허용(usable=true)"
   ]
  },
  "detail_page": {
   "spec_card": {
    "required": true,
    "fields": [
     "가로(cm)",
     "세로(cm)",
     "높이(cm)"
    ],
    "position": "상단 고정"
   },
   "bundle_default": true,
   "differentiation": [
    "묶음 구성",
    "규격 카드",
    "용도 차별화"
   ]
  },
  "copy_rules": {
   "block": [
    "의료효능",
    "질병 치료",
    "최상급",
    "100% 보장",
    "허위 과장"
   ]
  },
  "approval": {
   "file_name": "approval_<candidate_id>_<승인|반려>_<YYYYMMDD-HHMM>.json",
   "required_fields": [
    "candidate",
    "candidate_id",
    "action",
    "memo",
    "channel",
    "margin_pct",
    "supply_price",
    "sell_price",
    "actor",
    "at"
   ]
  },
  "security": {
   "key_env": "DOMEGGOOK_OPENAPI_KEY",
   "key_in_repo": "금지",
   "scan_exit": 1
  },
  "categories": [
   {
    "id": "storage_home",
    "name": "집·주방·틈새 수납"
   },
   {
    "id": "desk_office",
    "name": "책상·사무 정리"
   },
   {
    "id": "car_camp",
    "name": "차량·캠핑·작업장 수납"
   }
  ],
  "brand": {
   "note": "브랜드명은 대표님 확정 전이다. 후보는 상표·상호 충돌 조사 결과와 함께 문서(docs/브랜드_조사.md)에 남겼다.",
   "repo_name": "sourcing-app",
   "app_title": "소싱 파이프라인 (위탁판매)"
  },
  "updated": "2026-12-29",
  "review_points": {
   "purchase_confirm_krw": 0,
   "photo_video_review_focus": true,
   "conservative_reserve_default_krw": 1000,
   "note": "구매 확정 0원, 포토/동영상 리뷰 집중 지급 (500~1,000원). 마진 계산기에서는 보수적으로 1,000원 차감 기본."
  },
  "remote_area_shipping": {
   "required": true,
   "extra_cost_risk_krw": [
    4000,
    7000
   ],
   "note": "제주·도서산간 추가 배송비 미설정 시 주문당 4,000~7,000원 누수 차단 필수."
  },
  "restricted_category_block": [
   "KC 인증 대상",
   "전기/배터리 제품",
   "어린이 제품",
   "식품 접촉 주방용품(식기/밀폐용기 등)"
  ],
  "image_quality_gate": {
   "block_low_res_composite": true,
   "block_broken_chinese_text": true,
   "on_fail": "HOLD",
   "preferred": "고해상도 실사진 또는 usable=true 원본 기반 배경 정리 + 한국어 상단 실측 규격 카드 재가공"
  },
  "copyright_strict": {
   "other_seller_photos": "FORBIDDEN",
   "other_buyer_review_photos": "FORBIDDEN",
   "own_store_review_reuse": "BUYER_CONSENT_REQUIRED",
   "allowed_sources": [
    "도매매 usable=true 원본",
    "usable=true 자체 재가공본",
    "직접 구매 촬영본"
   ]
  },
  "settlement_note": "채널 수수료 + 결제/네이버페이 연동 수수료 + 부가세(10%) 반영 세후 기준 확인."
 },
 "channels": {
  "note": "채널별 수수료. 실제 값은 채널 정책에 따라 다르므로 확정 전 가정값이다. 판매가 기준 %로 계산한다.",
  "channels": [
   {
    "id": "smartstore",
    "name": "스마트스토어",
    "fee_pct": 2.0,
    "note": "네이버쇼핑 매출연동 수수료 가정"
   },
   {
    "id": "coupang",
    "name": "쿠팡",
    "fee_pct": 10.8,
    "note": "카테고리별 판매수수료 가정"
   }
  ]
 },
 "stages": [
  {
   "n": 1,
   "id": "sourcing_filter",
   "name": "수집 조건 설정",
   "input": "카테고리, 목표 마진",
   "output": "수집 조건 JSON(필터 6종)",
   "gate": "식품·파손·재고 부족 조건이 들어가면 거부",
   "fail": "조건을 고쳐 다시 실행",
   "human": "카테고리 방향 결정"
  },
  {
   "n": 2,
   "id": "collect",
   "name": "후보 수집",
   "input": "수집 조건 JSON",
   "output": "후보 목록(공급가·재고·MOQ·이미지 허용)",
   "gate": "읽기 전용 수집기. 키는 환경변수에서만 읽고 로그·파일에 남기면 실패",
   "fail": "키 설정 확인 후 재실행",
   "human": "없음(자동)"
  },
  {
   "n": 3,
   "id": "margin_calc",
   "name": "마진 계산",
   "input": "후보 목록 + 채널",
   "output": "순기여율 표",
   "gate": "순기여율 10% 미만은 HOLD",
   "fail": "묶음·구성 변경 후 다시 계산",
   "human": "묶음 구성 아이디어"
  },
  {
   "n": 4,
   "id": "image_rights",
   "name": "이미지·저작권 확인",
   "input": "후보 이미지",
   "output": "사용 허용 표시(usable)",
   "gate": "사용 허용이 아니면 제외",
   "fail": "다른 후보로 교체",
   "human": "이미지에 글자·로고가 있는지 눈으로"
  },
  {
   "n": 5,
   "id": "detail_page",
   "name": "상세페이지 제작",
   "input": "후보 정보 + 실측 규격",
   "output": "상세페이지 초안",
   "gate": "상단 규격 카드(가로×세로×높이 cm) 없으면 반려",
   "fail": "규격 카드 채워 다시 만들기",
   "human": "실측 규격 확인"
  },
  {
   "n": 6,
   "id": "copy_gate",
   "name": "금지·과장 문구 검사",
   "input": "상세페이지 문장",
   "output": "문구 검사 결과",
   "gate": "의료효능·최상급·허위 표현 차단",
   "fail": "문장 수정 후 재검사",
   "human": "표현 최종 확인"
  },
  {
   "n": 7,
   "id": "cross_qa",
   "name": "4단계 교차검수",
   "input": "상세페이지 + 규격 + 문구 결과",
   "output": "교차검수 기록",
   "gate": "검수 기록 없으면 승인 단계로 못 감",
   "fail": "지적 사항 수정 후 재검수",
   "human": "검수 의견 정리"
  },
  {
   "n": 8,
   "id": "owner_approval",
   "name": "대표님 승인",
   "input": "검수 통과 묶음",
   "output": "승인 또는 반려 기록",
   "gate": "반려면 사유 필수",
   "fail": "사유 반영 후 다시 올리기",
   "human": "최종 판단"
  },
  {
   "n": 9,
   "id": "listing",
   "name": "등록·기록",
   "input": "승인 기록",
   "output": "등록 결과 + 카이젠 로그",
   "gate": "승인 기록 없으면 등록 거부",
   "fail": "승인부터 다시",
   "human": "등록 후 판매 추이 확인"
  }
 ]
};
