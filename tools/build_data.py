#!/usr/bin/env python3
"""설정과 후보 목록을 화면이 읽는 app/data/*.js 로 바꾼다."""
from __future__ import annotations

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, "config", name), encoding="utf-8") as f:
        return json.load(f)


def write_js(name, var, data):
    path = os.path.join(ROOT, "app", "data", name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"window.{var} = ")
        json.dump(data, f, ensure_ascii=False, indent=2 if name == "candidates.js" else 1)
        f.write(";\n")
    print("wrote", os.path.relpath(path, ROOT))


def main() -> int:
    write_js("config.js", "APP_CONFIG", {
        "rules": read("rules.json"),
        "channels": read("channels.json"),
        "stages": read("stages.json"),
    })
    with open(os.path.join(ROOT, "data", "candidates.json"), encoding="utf-8") as f:
        cands = json.load(f)
    write_js("candidates.js", "APP_CANDIDATES = window.SOURCING_CANDIDATES", cands)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
