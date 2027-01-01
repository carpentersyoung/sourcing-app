#!/usr/bin/env node
"use strict";
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");
const path = require("path");
const root = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(root, "app/index.html"), "utf8");
const inline = html.match(/<script>\s*([\s\S]*?)<\/script>/);
assert(inline, "inline app script not found");

function render(candidates) {
  const elements = Object.create(null);
  function element(id) {
    if (!elements[id]) {
      elements[id] = {
        id,
        value: id === "cFee" ? "7.1" : "",
        textContent: "",
        innerHTML: "",
        style: {},
        querySelectorAll: () => [],
      };
    }
    return elements[id];
  }
  const document = {
    getElementById(id) {
      if (id === "moreBtn") return null;
      return element(id);
    },
  };
  const window = {
    APP_CANDIDATES: { candidates },
    SOURCING_CANDIDATES: { candidates },
    SOURCING_SUPPLIERS: { suppliers: [] },
  };
  vm.runInNewContext(inline[1], { window, document, navigator: {}, URL, Number, Date, Math, Array, String });
  return { list: element("rankList").innerHTML, net: element("cNet").textContent, pct: element("cPct").textContent };
}

const existing = JSON.parse(fs.readFileSync(path.join(root, "data/candidates.json"), "utf8"));
const current = render(existing.candidates);
assert(current.list.includes("근거 확인된 실측가 TOP (0건)"), "unverified rows entered the scored pool");
assert(current.list.includes("시장가 검증 대기 (100건"), "not all 100 candidates are pending");
assert(!current.list.includes("70,100원"), "legacy PASS price is still displayed");
assert(!current.list.includes("99,900원"), "an estimated price is still displayed");
assert(current.pct === "가정 순기여율 -", "empty calculator defaults to a made-up percentage");

const base = {
  id: "valid-1", name: "verified item", supply: 10000, sell: null,
  status: "UNVERIFIED", category: "storage_home", stock: 100, moq: 1,
  usable: true, source: "도매꾹 실측 · 무료배송",
  verified_sell: 30000,
  verified_sell_marketplace: "naver_shopping",
  verified_sell_source_url: "https://search.shopping.naver.com/catalog/123",
  verified_sell_same_item: true,
  verified_sell_checked_at: "2027-01-01T20:00:00+09:00",
};
const legacy = { ...base, id: "legacy", name: "legacy numeric sell", sell: 70100, verified_sell: null,
  verified_sell_marketplace: null, verified_sell_source_url: null,
  verified_sell_same_item: false, verified_sell_checked_at: null };
const badHost = { ...base, id: "bad-host", name: "wrong source host", verified_sell_source_url: "https://example.com/item/1" };
const noTimestamp = { ...base, id: "no-time", name: "no timestamp", verified_sell_checked_at: null };
const mocked = render([base, legacy, badHost, noTimestamp]);
assert(mocked.list.includes("근거 확인된 실측가 TOP (1건)"), "complete evidence did not qualify");
assert(mocked.list.includes("시장가 검증 대기 (3건"), "incomplete evidence was not held");
assert(mocked.list.includes("30,000원"), "verified Naver price is not shown");
assert(mocked.list.includes("search.shopping.naver.com/catalog/123"), "verified price source link is missing");
assert(!mocked.list.includes("70,100원"), "legacy sell amount leaked into the UI");
assert(!mocked.list.includes("25,000원"), "an incomplete price leaked into the UI");
console.log("PASS UI mock: evidence-gated TOP scoring, waiting pool, source link, and no default fake margin");
