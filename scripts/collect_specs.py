#!/usr/bin/env python3
"""Google Pixel観測所：機種スペック収集（フェーズ1）。

出典:
  主出典: Wikipedia（英語版）各機種記事の Infobox（wikitext API）。
          weight / battery / display が機種ラベル付きで構造化されて
          いるため、ラベル単位で厳密に抽出する。
  補助出典: Google公式サポート「Pixel スマートフォンのハードウェア
          技術仕様」。不足分の補完に使う。重量は「その他の地域」側
          （日本版相当）を採用し、米国(mmWave)側は使わない。
          ※ GSMArena はこのVMのIPで Turnstile 検証に阻まれ使用不可。

Wikimedia の robot policy に従い、専用UA・3秒間隔・429時は
バックオフして再試行する。保存先は model_specs テーブル。
"""
import html as html_mod
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import SCHEMA, TARGET_MODELS, record_run  # noqa: E402
import db_io  # noqa: E402

UA = "PixelKansokuBot/1.0 (price observatory; specs collection)"
INTERVAL = 3.0
TODAY = time.strftime("%Y-%m-%d")
GOOGLE_URL = ("https://support.google.com/pixelphone/answer/7158570"
              "?hl=ja")
API = ("https://en.wikipedia.org/w/api.php?action=parse&page=%s"
       "&prop=wikitext&format=json")

DISPLAY_NAME = {}
for _k in TARGET_MODELS:
    _n = _k.replace("google ", "").title()
    _n = _n.replace("(5g)", "(5G)")
    _n = re.sub(r"\bXl\b", "XL", _n)
    _n = re.sub(r"\b(\d+)A\b", r"\1a", _n)
    DISPLAY_NAME[_k] = _n
DISPLAY_NAME["google pixel fold"] = "Pixel Fold"

WIKI_TITLE = {
    "google pixel 3": "Pixel 3", "google pixel 3 xl": "Pixel 3",
    "google pixel 3a": "Pixel 3a", "google pixel 3a xl": "Pixel 3a",
    "google pixel 4": "Pixel 4", "google pixel 4 xl": "Pixel 4",
    "google pixel 4a": "Pixel 4a", "google pixel 4a (5g)": "Pixel 4a",
    "google pixel 5": "Pixel 5", "google pixel 5a (5g)": "Pixel 5a",
    "google pixel 6": "Pixel 6", "google pixel 6 pro": "Pixel 6",
    "google pixel 6a": "Pixel 6a",
    "google pixel 7": "Pixel 7", "google pixel 7 pro": "Pixel 7",
    "google pixel 7a": "Pixel 7a", "google pixel fold": "Pixel Fold",
    "google pixel 8": "Pixel 8", "google pixel 8 pro": "Pixel 8",
    "google pixel 8a": "Pixel 8a",
    "google pixel 9": "Pixel 9", "google pixel 9 pro": "Pixel 9",
    "google pixel 9 pro xl": "Pixel 9",
    "google pixel 9 pro fold": "Pixel 9 Pro Fold",
    "google pixel 9a": "Pixel 9a",
    "google pixel 10": "Pixel 10",
    "google pixel 10 pro": "Pixel 10 Pro",
    "google pixel 10 pro xl": "Pixel 10 Pro",
    "google pixel 10 pro fold": "Pixel 10 Pro Fold",
    "google pixel 10a": "Pixel 10a",
    "google pixel 11": "Pixel 11",
    "google pixel 11 pro": "Pixel 11 Pro",
    "google pixel 11 pro xl": "Pixel 11 Pro",
    "google pixel 11 pro fold": "Pixel 11 Pro Fold",
}


def fetch(url, timeout=45, backoff=0):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "ja"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as e:
        if e.code == 429 and backoff < 2:
            wait = 45 * (backoff + 1)
            print("429: backoff %ds" % wait, flush=True)
            time.sleep(wait)
            return fetch(url, timeout, backoff + 1)
        raise


def to_text(h):
    t = re.sub(r"<script.*?</script>", " ", h, flags=re.S)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html_mod.unescape(t))


def field_of(wikitext, field):
    m = re.search(r"\|\s*%s\s*=(.*?)(?=\n\|\s*[a-z_0-9]+\s*=|\n\}\})"
                  % field, wikitext, re.S)
    return m.group(1) if m else ""


def entries_of(field_text):
    """'''Label:''' value | '''Label2:''' value 形式を (label, text) に割る。"""
    parts = re.split(r"'''", field_text)
    entries = []
    for i in range(1, len(parts) - 1, 2):
        label = parts[i].strip().rstrip(":").strip()
        val = parts[i + 1] if i + 1 < len(parts) else ""
        entries.append((label, val))
    return entries


def pick_value(field_text, model_name):
    """機種ラベルに対応する値テキストを返す。ラベル無しなら全体。"""
    entries = entries_of(field_text)
    if not entries:
        return field_text
    for label, val in entries:
        if label.lower() == model_name.lower():
            return val
    # 「Pixel 9 and 9 Pro:」のような複合ラベルを展開して照合
    for label, val in entries:
        parts = [p.strip() for p in label.split(" and ")]
        expanded = []
        for p in parts:
            if p.lower().startswith("pixel"):
                expanded.append(p)
            else:
                expanded.append("Pixel " + p)
        if model_name.lower() in [e.lower() for e in expanded]:
            return val
    for label, val in entries:
        if label.lower().startswith(model_name.lower()):
            return val
    return ""


def clean(text):
    t = text.replace("&nbsp;", " ").replace("{{nbsp}}", " ")
    t = t.replace("[[", "").replace("]]", "")
    return t


def val_weight(text):
    text = clean(text)
    m = re.search(r"\{\{convert\|(\d+(?:\.\d+)?)(?:-\d+(?:\.\d+)?)?\|g",
                  text)
    if m:
        return float(m.group(1))
    m = re.search(r"\{\{convert\|(\d+(?:\.\d+)?)\|oz\|g", text)
    if m:
        return round(float(m.group(1)) * 28.3495)
    m = re.search(r"(\d{2,3}(?:\.\d+)?)\s*g\b", text)
    return float(m.group(1)) if m else None


def val_battery(text):
    text = clean(text)
    m = re.search(r"(\d[\d,]*)\s*mAh", text)
    if not m:
        m = re.search(r"(\d[\d,]*)[^0-9]{0,20}?mAh", text)
    return int(m.group(1).replace(",", "")) if m else None


def val_display(text, is_fold):
    text = clean(text)
    vals = []
    for m in re.finditer(
            r"\{\{convert\|(\d(?:\.\d{1,2})?)\|in|(\d\.\d{1,2})\s*"
            r"(?:in\b|inches)", text):
        vals.append(float(m.group(1) or m.group(2)))
    if not vals:
        for m in re.finditer(
                r"\{\{convert\|(\d{2,3}(?:\.\d+)?)\|mm\|in", text):
            vals.append(round(float(m.group(1)) / 25.4, 1))
    if not vals:
        return None
    return max(vals) if is_fold else vals[0]


def wiki_article_specs(title):
    raw = fetch(API % urllib.parse.quote(title.replace(" ", "_")))
    d = json.loads(raw)
    return d["parse"]["wikitext"]["*"]


def parse_google_specs():
    txt = to_text(fetch(GOOGLE_URL))
    parts = re.split(r"Google (Pixel [^、,（]{1,40}?)(?:（\d{4}）)?"
                     r"\s*の技術仕様", txt)
    specs = {}
    for i in range(1, len(parts) - 1, 2):
        name = parts[i].strip().lower()
        if " google pixel " in name:
            name = "pixel " + name.split(" google pixel ")[-1]
        body = parts[i + 1]
        battery = None
        bm = re.search(r"標準\s*[:：]?\s*(\d[\d,]*)\s*mAh", body)
        if not bm:
            bm = re.search(r"(\d[\d,]*)\s*mAh", body)
        if bm:
            battery = int(bm.group(1).replace(",", ""))
        weight = None
        wm0 = re.search(r"重量\s*(\d{2,3}(?:\.\d+)?)\s*g\b", body)
        if wm0:
            weight = float(wm0.group(1))
        wi = body.find("その他の地域")
        seg = body[wi:wi + 400] if wi >= 0 else body[:1500]
        wm = re.search(r"(\d{2,3}(?:\.\d)?)\s*g\b", seg)
        if wm and weight is None:
            weight = float(wm.group(1))
        if weight is None:
            for gm in re.finditer(r"(\d{2,3}(?:\.\d+)?)\s*g\b", body):
                v = float(gm.group(1))
                if 100 <= v <= 350:
                    weight = v
                    break
        disp = None
        di = body.find("ディスプレイ")
        dseg = body[di:di + 600] if di >= 0 else body
        dms = re.findall(r"(\d\.\d{1,3}|\d)\s*インチ", dseg)
        if dms:
            vals = [round(float(x), 1) for x in dms]
            disp = max(vals) if "fold" in name else vals[0]
        if battery or weight or disp:
            specs[name] = (battery, weight, disp)
    return specs


def main():
    conn = sqlite3.connect(db_io.DB_PATH)
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM model_specs")
    conn.commit()
    google = {}
    try:
        google = parse_google_specs()
        print("google sections:", sorted(google.keys()), flush=True)
    except Exception as e:
        print("google specs FAILED %r" % e, flush=True)
    wiki_cache = {}
    stored = 0
    missing = []
    for key in TARGET_MODELS:
        name = DISPLAY_NAME[key]
        is_fold = "fold" in key
        battery = weight = disp = None
        sources = []
        title = WIKI_TITLE.get(key)
        if title:
            if title not in wiki_cache:
                try:
                    wiki_cache[title] = wiki_article_specs(title)
                except Exception as e:
                    print("wiki %s FAILED %r" % (title, e), flush=True)
                    wiki_cache[title] = ""
                time.sleep(INTERVAL)
            wt = wiki_cache[title]
            if wt:
                def picked(field):
                    p = pick_value(field_of(wt, field), name)
                    if not p and is_fold:
                        p = field_of(wt, field)
                    return p
                battery = val_battery(picked("battery"))
                weight = val_weight(picked("weight"))
                disp = val_display(picked("display"), is_fold)
                if battery or weight or disp:
                    sources.append("wikipedia")
        g = google.get(name.lower())
        if g:
            # 公式（日本版相当）を優先し、Wikipedia で不足を補う
            battery = g[0] or battery
            weight = g[1] or weight
            disp = g[2] or disp
            if any(g):
                sources.insert(0, "google_support")
        if battery or weight or disp:
            conn.execute(
                "INSERT OR REPLACE INTO model_specs"
                " (model_key, model_name, battery, weight_g,"
                "  display_inch, source, note)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, "Google " + name, battery, weight, disp,
                 "+".join(sources), ""))
            stored += 1
            print("%s: battery=%s weight=%s display=%s (%s)"
                  % (key, battery, weight, disp, "+".join(sources)),
                  flush=True)
        else:
            missing.append(key)
            print("%s: NO SPECS" % key, flush=True)
    conn.commit()
    record_run(conn, TODAY, "specs", len(TARGET_MODELS), stored,
               "充足 %d/%d機種。未取得: %s"
               % (stored, len(TARGET_MODELS), ",".join(missing)))
    conn.close()
    print("specs stored=%d missing=%s" % (stored, missing), flush=True)


if __name__ == "__main__":
    main()
