window.SOURCING_SUPPLIERS = {
  "updated_at": "2027-01-01T19:16:00+09:00",
  "purpose": "수납의 모든 것 — 멀티 도매처 병렬 소싱 공식 Open API 현황 (검증 완료)",
  "suppliers": [
    {
      "id": "domeggook",
      "name": "도매꾹 / 도매매",
      "api_type": "REST Open API (ver 4.1, JSON)",
      "endpoint": "https://domeggook.com/ssl/api/",
      "auth": "API Key (aid) · 보관함 등록 완료",
      "status": "ACTIVE_KEY_READY",
      "status_label": "✅ API 키 보유 · 15건 실측 완료",
      "note": "단일 상품 MOQ=1 필터 필수, 상세설명 이미지 사용허용 개별 확인 필요"
    },
    {
      "id": "ownerclan",
      "name": "오너클랜 (OwnerClan)",
      "api_type": "GraphQL Open API v1",
      "endpoint": "https://api.ownerclan.com/v1/graphql",
      "auth": "JWT Bearer (https://auth.ownerclan.com/auth, 유효 1개월)",
      "status": "NEED_SIGNUP_API",
      "status_label": "🔑 2순위 추천 · API센터 신청 필요",
      "note": "구 도메인 ownerclan.xyz 종료됨(반드시 ownerclan.com 사용). 위탁 낱개배송 최적화"
    },
    {
      "id": "domesin",
      "name": "도매의신 (Domesin)",
      "api_type": "REST / JSON API (v13/v11)",
      "endpoint": "https://data.domesin.com/API/v13/item_list.php",
      "auth": "api_key + m_id (마이페이지 내정보수정 즉시 발급)",
      "status": "NEED_SIGNUP_API",
      "status_label": "🔑 3순위 · 무료 키 즉시 발급",
      "note": "페이지당 최대 500건, 신규상품/재고/자동발주/송장 지원"
    },
    {
      "id": "onchannel",
      "name": "온채널 (OnChannel)",
      "api_type": "무료 API 연동 (조건부)",
      "endpoint": "https://www.onchannel.co.kr/",
      "auth": "API Token (전문셀러 승인·약정 필요)",
      "status": "CONDITIONAL",
      "status_label": "📋 조건부 · 76만+ 상품 (중가 방어 유리)",
      "note": "2.6만 공급사·76만+ 상품, 전문셀러 자격 취득 후 연동"
    },
    {
      "id": "zentrade",
      "name": "젠트레이드 (Zentrade)",
      "api_type": "RESTful API",
      "endpoint": "https://www.zentrade.co.kr/",
      "auth": "JWT Bearer + Secret Key",
      "status": "CONDITIONAL",
      "status_label": "📋 후보 · B2B 사업자 승인 후 연동",
      "note": "대량 상품 마스터·옵션 재고·자동발주/반품 트래킹 지원"
    }
  ]
};
