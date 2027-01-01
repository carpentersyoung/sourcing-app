/* 소싱 파이프라인 화면. 데이터는 config/*.json 에서 build_data.py 가 만든 app/data/*.js 만 읽는다. */
(function () {
  "use strict";
  var CFG = window.APP_CONFIG || {};
  var RULES = CFG.rules || {};
  var CHANNELS = (CFG.channels || {}).channels || [];
  var STAGES = CFG.stages || [];
  var CANDS = (window.APP_CANDIDATES || {}).candidates || [];

  function el(t, c, x) { var e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }

  function activate(id) {
    document.querySelectorAll(".tab").forEach(function (x) { x.setAttribute("aria-selected", String(x.dataset.tab === id)); });
    document.querySelectorAll("section").forEach(function (s) { s.classList.toggle("on", s.id === id); });
  }
  document.querySelectorAll(".tab").forEach(function (t) {
    t.addEventListener("click", function () { activate(t.dataset.tab); window.scrollTo({ top: 0, behavior: "smooth" }); });
  });
  if (location.hash && document.getElementById(location.hash.slice(1))) { activate(location.hash.slice(1)); } else { activate("compare"); }

  /* 머리말 */
  var sub = document.querySelector(".sub");
  if (sub) sub.textContent = "단계 " + STAGES.length + "개 · 마진 기준 순기여율 " +
    ((RULES.margin || {}).min_contrib_pct || "-") + "% 이상 · 품목 필터 " +
    (((RULES.filters || {}).items || []).length) + "종 · 규칙 v" + (RULES.version || "-");

  /* ---------- 보드 ---------- */
  var STATE = {
    done: { label: "완료", mark: "✓", cls: "st-done" },
    run: { label: "진행 중", mark: "▶", cls: "st-run" },
    block: { label: "반려·차단", mark: "!", cls: "st-block" },
    wait: { label: "대기", mark: "·", cls: "st-wait" }
  };
  var demo = false;
  function stateKey(i) {
    if (demo) return i < 5 ? "done" : (i === 5 ? "run" : (i === 6 ? "block" : "wait"));
    return "wait";
  }
  var stageCards = [];
  function renderBoard() {
    stageCards = [];
    var list = document.getElementById("stageList"); list.innerHTML = "";
    STAGES.forEach(function (s, i) {
      var k = stateKey(i);
      var card = el("div", "card stage " + STATE[k].cls);
      var head = el("button", "shead"); head.type = "button"; head.setAttribute("aria-expanded", "false");
      head.appendChild(el("span", "sdot", STATE[k].mark));
      head.appendChild(el("span", "snum", ("0" + s.n).slice(-2)));
      head.appendChild(el("span", "sname-main", s.name));
      head.appendChild(el("span", "sbadge", STATE[k].label));
      card.appendChild(head);
      var det = el("div", "sdetail"), kv = el("div", "kv");
      [["입력", s.input], ["출력", s.output], ["통과 조건", s.gate], ["실패하면", s.fail], ["사람이 할 일", s.human]].forEach(function (p) {
        var d = el("div"); d.appendChild(el("b", null, p[0])); d.appendChild(el("span", null, p[1])); kv.appendChild(d);
      });
      det.appendChild(kv); card.appendChild(det);
      head.addEventListener("click", function () {
        var open = card.classList.toggle("open"); head.setAttribute("aria-expanded", String(open));
      });
      list.appendChild(card);
      stageCards.push(card);
    });
  }
  function drawStepper() {
    var box = document.getElementById("stepper"); box.innerHTML = "";
    var done = 0;
    STAGES.forEach(function (s, i) {
      var k = stateKey(i); if (k === "done") done++;
      var li = el("li"), b = el("button", "node " + STATE[k].cls);
      b.type = "button";
      b.appendChild(el("span", "dot", STATE[k].mark));
      b.appendChild(el("span", "nn", String(s.n)));
      b.appendChild(el("span", "nm", s.name));
      b.appendChild(el("span", "sl", STATE[k].label));
      b.addEventListener("click", function () {
        var c = stageCards[i]; if (!c) return;
        c.classList.add("open"); c.scrollIntoView({ behavior: "smooth", block: "center" });
      });
      li.appendChild(b); box.appendChild(li);
    });
    var pct = STAGES.length ? Math.round(done / STAGES.length * 100) : 0;
    var _pf = document.getElementById("progFill"); if (_pf) _pf.style.width = pct + "%";
    var _sp = document.getElementById("sumPct"); if (_sp) _sp.textContent = pct + "%";
    var _ss = document.getElementById("sumSub"); if (_ss) _ss.textContent = done + "/" + STAGES.length + " 완료";
  }
  renderBoard(); drawStepper();
  var _dc = document.getElementById("demoChip"); if (_dc) _dc.addEventListener("click", function () {
    demo = !demo; this.setAttribute("aria-pressed", String(demo));
    this.textContent = demo ? "예시 끄기" : "상태 예시 보기";
    renderBoard(); drawStepper();
  });

  /* ---------- 계산 ---------- */
  function feeOf(cid) {
    for (var i = 0; i < CHANNELS.length; i++) if (CHANNELS[i].id === cid) return Number(CHANNELS[i].fee_pct);
    return 0;
  }
  function compute(supply, sell, feePct, retPct) {
    var fee = Math.round(sell * feePct / 100), ret = Math.round(sell * retPct / 100);
    var contrib = sell - supply - fee - ret;
    return { fee: fee, ret: ret, contrib: contrib, pct: sell ? contrib / sell * 100 : 0 };
  }
  // 10% 이상 PASS, 7.0~9.99%는 자동화 가능 + CS 위험 낮음일 때만 TEST_OK, 그 밖은 NO_GO
  var FLAGS = { automatable: false, lowCs: false };
  function verdict(pct) {
    var m = RULES.margin || {};
    if (pct >= (m.min_contrib_pct || 10)) return ["pass", "PASS"];
    if (pct >= (m.test_ok_min_pct || 7) && FLAGS.automatable && FLAGS.lowCs) return ["test", "TEST_OK"];
    return ["no", "NO_GO"];
  }
  var CATS = (RULES.categories || []);
  var catFilter = "all";
  function catName(id) { for (var i = 0; i < CATS.length; i++) if (CATS[i].id === id) return CATS[i].name; return ""; }

  /* 채널 선택 */
  var chSel = document.getElementById("cChannel");
  CHANNELS.forEach(function (c) {
    var o = document.createElement("option"); o.value = c.id; o.textContent = c.name + " (" + c.fee_pct + "%)";
    chSel.appendChild(o);
  });
  // 기본 채널은 네이버 스마트스토어(확정). 없으면 첫 채널.
  var def = CHANNELS.filter(function (c) { return c.id === "smartstore" || c.id === "naver" || (c.name || "").indexOf("스마트스토어") >= 0 || (c.name || "").indexOf("네이버") >= 0; })[0] || CHANNELS[0];
  chSel.value = def ? def.id : "";
  function currentFee() { return feeOf(chSel.value); }
  document.getElementById("cFee").value = currentFee();
  function syncNotes() {
    var c = CHANNELS.filter(function (x) { return x.id === chSel.value; })[0];
    var n = document.getElementById("cmpNote");
    if (n && c) n.textContent = "표의 값은 지시 메일에 적힌 예시입니다(미검증). 지금은 " + c.name + " 수수료 " +
      c.fee_pct + "% · 반품 충당 " + document.getElementById("cRet").value + "% · 배송비 구매자 부담으로 계산했습니다.";
  }

  /* 후보 카드(모바일 최적화) */
  var tb = document.querySelector("#cmpTable tbody");
  function drawTable() {
    var tableWrap = tb.closest(".tablewrap");
    var cardBox = document.getElementById("cmpCards");
    if (!cardBox) {
      cardBox = el("div");
      cardBox.id = "cmpCards";
      cardBox.style.cssText = "display:flex;flex-direction:column;gap:10px;";
      tableWrap.parentNode.insertBefore(cardBox, tableWrap);
      tableWrap.style.display = "none";
    }
    cardBox.innerHTML = "";
    var retPct = Number(document.getElementById("cRet").value) || 0;
    var fee = currentFee();
    CANDS.filter(function (c) { return catFilter === "all" || c.category === catFilter; }).forEach(function (c) {
      var r = compute(c.supply, c.sell, fee, retPct), b = verdict(r.pct);
      var card = el("div");
      card.style.cssText = "background:rgba(255,255,255,.04);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:8px;";
      var top = el("div");
      top.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;";
      var titleEl;
      if (/^\d+$/.test(String(c.id))) {
        titleEl = document.createElement("a");
        titleEl.href = "https://domeme.domeggook.com/s/" + encodeURIComponent(c.id);
        titleEl.target = "_blank"; titleEl.rel = "noopener";
        titleEl.style.cssText = "color:#f2cf64;font-weight:800;font-size:15px;text-decoration:underline;";
        titleEl.textContent = c.name + " ↗";
      } else {
        titleEl = el("strong", null, c.name);
        titleEl.style.cssText = "font-size:15px;";
      }
      var badge = el("span", "st " + b[0], b[1]);
      top.appendChild(titleEl); top.appendChild(badge);
      var mid = el("div");
      mid.style.cssText = "display:flex;flex-wrap:wrap;gap:6px 12px;font-size:13px;color:#b8c7da;";
      mid.appendChild(el("span", null, "공급 " + Number(c.supply).toLocaleString() + "원"));
      mid.appendChild(el("span", null, "판매 " + Number(c.sell).toLocaleString() + "원"));
      var pctSpan = el("strong", null, "순기여 " + r.pct.toFixed(1) + "%");
      pctSpan.style.color = b[0] === "pass" ? "#34d399" : (b[0] === "test" ? "#fbbf24" : "#f87171");
      mid.appendChild(pctSpan);
      var meta = el("div");
      meta.style.cssText = "font-size:11px;color:#7e93ad;";
      meta.textContent = (/^\d+$/.test(String(c.id)) ? "실측 · 수수료 " : "예시(API 연동 전) · 수수료 ") + r.fee.toLocaleString() + "원 · 반품 " + r.ret.toLocaleString() + "원";
      card.appendChild(top); card.appendChild(mid); card.appendChild(meta);
      cardBox.appendChild(card);
    });
  }

  function updCalc() {
    var supply = +document.getElementById("cIn").value || 0;
    var sell = +document.getElementById("cOut").value || 0;
    var feePct = +document.getElementById("cFee").value || 0;
    var retPct = +document.getElementById("cRet").value || 0;
    if (!sell) return;
    var r = compute(supply, sell, feePct, retPct), b = verdict(r.pct);
    document.getElementById("calcPct").textContent = r.pct.toFixed(1) + "%";
    var bd = document.getElementById("calcBadge"); bd.className = "st " + b[0]; bd.textContent = b[1];
    document.getElementById("calcDetail").textContent =
      "수수료 " + r.fee.toLocaleString() + "원 · 반품 충당 " + r.ret.toLocaleString() +
      "원 · 남는 금액 " + r.contrib.toLocaleString() + "원 (판매가 " + sell.toLocaleString() + "원)";
  }
  chSel.addEventListener("change", function () {
    document.getElementById("cFee").value = currentFee();
    updCalc(); drawTable(); drawPreview(); syncNotes();
  });
  ["cIn", "cOut", "cFee", "cRet"].forEach(function (id) {
    document.getElementById(id).addEventListener("input", function () { updCalc(); drawTable(); syncNotes(); });
  });
  // 카테고리 칩 + 판정 조건 체크박스
  var chipBox = document.getElementById("catChips");
  if (chipBox) {
    var all = document.createElement("button");
    all.className = "chip"; all.type = "button"; all.textContent = "전체"; all.setAttribute("aria-pressed", "true");
    all.addEventListener("click", function () { catFilter = "all"; setChips(); drawTable(); });
    chipBox.appendChild(all);
    CATS.forEach(function (c) {
      var b = document.createElement("button");
      b.className = "chip"; b.type = "button"; b.textContent = c.name; b.dataset.cat = c.id; b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", function () { catFilter = c.id; setChips(); drawTable(); });
      chipBox.appendChild(b);
    });
    function setChips() {
      chipBox.querySelectorAll(".chip").forEach(function (x) {
        var on = (catFilter === "all" && !x.dataset.cat) || (x.dataset.cat === catFilter);
        x.setAttribute("aria-pressed", String(on));
      });
    }
  }
  ["fAuto", "fCs"].forEach(function (id) {
    var box = document.getElementById(id);
    if (!box) return;
    box.addEventListener("change", function () {
      FLAGS.automatable = document.getElementById("fAuto").checked;
      FLAGS.lowCs = document.getElementById("fCs").checked;
      drawTable(); updCalc(); drawPreview();
    });
  });
  updCalc(); drawTable(); syncNotes();

  /* ---------- 승인 ---------- */
  var sel = document.getElementById("cand");
  function fillCandSelect() {
    sel.innerHTML = "";
    var retPct = Number(document.getElementById("cRet").value) || 0, fee = currentFee();
    CANDS.forEach(function (c) {
      var r = compute(c.supply, c.sell, fee, retPct);
      var o = document.createElement("option"); o.value = c.id;
      o.textContent = c.name + " · 순기여율 " + r.pct.toFixed(1) + "%";
      sel.appendChild(o);
    });
  }
  function candById(id) { for (var i = 0; i < CANDS.length; i++) if (CANDS[i].id === id) return CANDS[i]; return null; }
  function drawPreview() {
    var c = candById(sel.value); if (!c) return;
    var retPct = Number(document.getElementById("cRet").value) || 0, fee = currentFee();
    var r = compute(c.supply, c.sell, fee, retPct), b = verdict(r.pct);
    var box = document.getElementById("candPreview"); box.innerHTML = "";
    var h = el("div"); h.style.cssText = "display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px";
    h.appendChild(el("b", null, c.name));
    h.appendChild(el("span", "st " + b[0], b[1]));
    box.appendChild(h);
    var link = el("a", null, "도매매에서 보기(검색 링크)");
    link.href = "https://domeggook.com/main/item/itemList.php?kw=" + encodeURIComponent(c.name);
    link.target = "_blank"; link.rel = "noopener";
    link.style.cssText = "color:var(--accent);font-size:13px;font-weight:700;text-decoration:none";
    box.appendChild(link);
    box.appendChild(el("p", "note", "공급 " + Number(c.supply).toLocaleString() + "원 · 판매 " +
      Number(c.sell).toLocaleString() + "원 · 순기여율 " + r.pct.toFixed(1) + "% · 출처 " + (c.source || "-")));
    var sp = el("div", "spec");
    var spec = c.spec || {};
    [["가로", spec.w], ["세로", spec.d], ["높이", spec.h]].forEach(function (t) {
      var d = el("div");
      d.appendChild(el("b", null, (t[1] == null ? "-" : t[1]) + "cm"));
      d.appendChild(el("span", null, t[0]));
      sp.appendChild(d);
    });
    box.appendChild(el("p", "note", "상세페이지 상단 규격 카드(실측 값). 값이 비면 승인 전에 채워야 합니다."));
    box.appendChild(sp);
  }
  fillCandSelect(); sel.addEventListener("change", drawPreview); drawPreview();

  function stamp(d) {
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + "-" + p(d.getHours()) + p(d.getMinutes());
  }
  function makeRecord(action) {
    var c = candById(sel.value); if (!c) return;
    var memo = document.getElementById("memo").value.trim();
    var note = document.getElementById("apprNote");
    if (action === "반려" && !memo) { note.textContent = "반려할 때는 메모가 있어야 합니다."; return; }
    var retPct = Number(document.getElementById("cRet").value) || 0;
    var r = compute(c.supply, c.sell, currentFee(), retPct);
    var now = new Date();
    var rec = {
      candidate: c.name, candidate_id: c.id, action: action, memo: memo,
      channel: chSel.value, channel_fee_pct: currentFee(), return_reserve_pct: retPct,
      margin_pct: Number(r.pct.toFixed(1)), supply_price: c.supply, sell_price: c.sell,
      spec: c.spec || {}, actor: "대표님",
      at: now.toISOString().slice(0, 16).replace("T", " ")
    };
    document.getElementById("out").value = JSON.stringify(rec, null, 1);
    note.textContent = "파일 이름: approval_" + c.id + "_" + action + "_" + stamp(now) +
      ".json — team_inbox에 이 이름으로 올리면 그게 원본입니다. 이 화면은 저장하지 않습니다.";
  }
  document.getElementById("btnOk").addEventListener("click", function () { makeRecord("승인"); });
  document.getElementById("btnNo").addEventListener("click", function () { makeRecord("반려"); });
  document.getElementById("btnCopy").addEventListener("click", function () {
    var o = document.getElementById("out");
    if (!o.value) return;
    navigator.clipboard.writeText(o.value).then(function () {
      document.getElementById("apprNote").textContent = "복사했습니다. team_inbox 파일에 붙여 넣으세요.";
    }, function () { o.select(); document.getElementById("apprNote").textContent = "복사 권한이 없어 글자를 선택해 두었습니다."; });
  });
})();
