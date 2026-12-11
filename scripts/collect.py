#!/usr/bin/env python3
"""Google Pixel観測所フェーズ1収集（マスター＋フリマ）。

出典（2026-12-10 実測、research-sources.md 参照）:
  - master: ソフマップ買取「ラクウル」(raku-uru.sofmap.com) の
    Pixel キーワード検索。JAN単位でマスター化する（モトローラと同方式）。
    買取価格は画像化されているため価格は取らない（マスター専用）。
  - furima: Yahoo!フリマ (paypayfleamarket.yahoo.co.jp) の出品中相場。
    埋め込み JSON 正規表現で抽出する（モトローラと同一手法）。
    Pixel は容量で価格が大きく変わるため、機種×容量グループで集計する。

厳密フィルタ: 対象34機種（日本発売 Pixel 3以降）に model_key が一致し、
非電話語を含まない商品だけを採用する。除外は理由別に数えて runs に残す。
"""
import html as html_mod
import json
import os
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE, "data", "kansoku.db")
RAW_DIR = os.path.join(BASE, "data", "raw")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36")
INTERVAL = 1.2

SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
  code TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  rarity TEXT,
  series TEXT,
  series_name TEXT,
  card_code TEXT,
  part TEXT,
  parallel INTEGER NOT NULL DEFAULT 0,
  variant TEXT,
  first_seen TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  image_url TEXT
);
CREATE TABLE IF NOT EXISTS prices (
  code TEXT NOT NULL,
  source TEXT NOT NULL,
  date TEXT NOT NULL,
  price INTEGER,
  stock INTEGER,
  PRIMARY KEY (code, source, date)
);
CREATE TABLE IF NOT EXISTS furima_stats (
  code TEXT NOT NULL,
  date TEXT NOT NULL,
  mean INTEGER,
  median INTEGER,
  count INTEGER NOT NULL,
  min INTEGER,
  PRIMARY KEY (code, date)
);
CREATE TABLE IF NOT EXISTS runs (
  date TEXT NOT NULL,
  source TEXT NOT NULL,
  fetched INTEGER NOT NULL,
  stored INTEGER NOT NULL,
  note TEXT,
  PRIMARY KEY (date, source)
);
CREATE TABLE IF NOT EXISTS model_specs (
  model_key TEXT PRIMARY KEY,
  model_name TEXT,
  battery INTEGER,
  weight_g REAL,
  display_inch REAL,
  source TEXT,
  note TEXT
);
"""


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "ja"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def record_run(conn, today, source, fetched, stored, note=""):
    conn.execute(
        "INSERT OR REPLACE INTO runs (date, source, fetched, stored, note)"
        " VALUES (?, ?, ?, ?, ?)", (today, source, fetched, stored, note))
    conn.commit()


class AbortSource(Exception):
    """出典単位の打ち切り（403・例外の連続）用。"""


class Guard:
    """出典単位の打ち切りガード。

    HTTP 401/403 が deny_limit 回連続、または例外が err_limit 回連続
    したら AbortSource を投げ、その出典の収集を打ち切る。
    """

    def __init__(self, name, deny_limit=3, err_limit=5):
        self.name = name
        self.deny_limit = deny_limit
        self.err_limit = err_limit
        self.deny = 0
        self.err = 0

    def fetch(self, url, timeout=40):
        try:
            h = fetch(url, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                self.deny += 1
                self.err += 1
                print("%s: HTTP %d (deny=%d) %s"
                      % (self.name, e.code, self.deny, url), flush=True)
                if self.deny >= self.deny_limit:
                    raise AbortSource(
                        "%s: access denied x%d" % (self.name, self.deny))
                raise
            self.err += 1
            if self.err >= self.err_limit:
                raise AbortSource("%s: errors x%d" % (self.name, self.err))
            raise
        except AbortSource:
            raise
        except Exception:
            self.err += 1
            if self.err >= self.err_limit:
                raise AbortSource("%s: errors x%d" % (self.name, self.err))
            raise
        self.deny = 0
        self.err = 0
        return h


# ---------- 機種同定 ----------
# 対象34機種（日本発売 Pixel 3以降）。キーは正規化した表示名。
TARGET_MODELS = [
    "google pixel 3", "google pixel 3 xl",
    "google pixel 3a", "google pixel 3a xl",
    "google pixel 4", "google pixel 4 xl",
    "google pixel 4a", "google pixel 4a (5g)",
    "google pixel 5", "google pixel 5a (5g)",
    "google pixel 6", "google pixel 6 pro", "google pixel 6a",
    "google pixel 7", "google pixel 7 pro", "google pixel 7a",
    "google pixel fold",
    "google pixel 8", "google pixel 8 pro", "google pixel 8a",
    "google pixel 9", "google pixel 9 pro", "google pixel 9 pro xl",
    "google pixel 9 pro fold", "google pixel 9a",
    "google pixel 10", "google pixel 10 pro", "google pixel 10 pro xl",
    "google pixel 10 pro fold", "google pixel 10a",
    "google pixel 11", "google pixel 11 pro", "google pixel 11 pro xl",
    "google pixel 11 pro fold",
]
TARGET_SET = set(TARGET_MODELS)

SERIES_OF = {}
for _k in TARGET_MODELS:
    _m = re.search(r"pixel (\d+)", _k)
    _gen = _m.group(1) if _m else "7"  # Fold(初代) は 7 世代
    SERIES_OF[_k] = ("pixel" + _gen, "Google Pixel " + _gen)


def model_key(name):
    """商品名から対象機種キーを返す。対象外は None。"""
    s = " " + re.sub(r"\s+", " ", name.lower().replace("　", " ")) + " "
    s = s.replace("pixel", " pixel ")
    s = re.sub(r"\s+", " ", s)
    m = re.search(r" pixel (\d+) pro fold\b", s)
    if m:
        return "google pixel %s pro fold" % m.group(1)
    m = re.search(r" pixel (\d+) pro xl\b", s)
    if m:
        return "google pixel %s pro xl" % m.group(1)
    m = re.search(r" pixel (\d+) pro\b", s)
    if m:
        return "google pixel %s pro" % m.group(1)
    m = re.search(r" pixel (\d+)a xl\b", s)
    if m:
        return "google pixel %sa xl" % m.group(1)
    m = re.search(r" pixel (\d+)a \(5g\)", s)
    if m:
        return "google pixel %sa (5g)" % m.group(1)
    m = re.search(r" pixel (\d+)a 5g\b", s)
    if m:
        return "google pixel %sa (5g)" % m.group(1)
    m = re.search(r" pixel (\d+)a\b", s)
    if m:
        if m.group(1) == "5":
            # 日本発売の 5a は 5a (5G) のみ
            return "google pixel 5a (5g)"
        return "google pixel %sa" % m.group(1)
    m = re.search(r" pixel (\d+) xl\b", s)
    if m:
        return "google pixel %s xl" % m.group(1)
    m = re.search(r" pixel fold\b", s)
    if m:
        return "google pixel fold"
    m = re.search(r" pixel (\d+)\b", s)
    if m:
        return "google pixel %s" % m.group(1)
    return None


NON_PHONE_WORDS = ("tablet", "watch", "buds", "ケース", "カバー",
                   "バンド", "充電器", "アダプタ", "フィルム", "イヤホン",
                   "ストラップ", "ホルダー", "タグ", "tag", "レンズ",
                   "スピーカー", "nest", "chromecast", "スタンド")


def parse_storage_gb(text):
    """ストレージ容量を GB 数で返す。取れなければ None。"""
    m = re.search(r"メモリ/ストレージ：\d+\s*GB\s*/\s*(\d+)\s*(GB|TB)", text)
    if m:
        return int(m.group(1)) * (1024 if m.group(2) == "TB" else 1)
    cands = []
    for m in re.finditer(r"(\d+)\s*(GB|TB)", text):
        v = int(m.group(1)) * (1024 if m.group(2) == "TB" else 1)
        if v >= 32:
            cands.append(v)
    if not cands:
        return None
    # 「16GB/512GB」のような RAM/ストレージ併記は後ろがストレージ
    return cands[-1]


def storage_label(gb):
    if gb is None:
        return ""
    if gb >= 1024 and gb % 1024 == 0:
        return "%dTB" % (gb // 1024)
    return "%dGB" % gb


CARRIER_PREFIX_RE = re.compile(r"^【([^】]+)】\s*")


def split_product_name(name):
    """Pixel 商品名 → (carrier, storage_label, model_code)。"""
    carrier = ""
    m = CARRIER_PREFIX_RE.match(name)
    rest = name
    if m:
        tag = m.group(1)
        low = tag.lower()
        if "SIMフリー" in tag or "simフリー" in low:
            carrier = "SIMフリー"
        elif "ドコモ" in tag or "docomo" in low:
            carrier = "NTTドコモ"
        elif "ソフトバンク" in tag or "softbank" in low:
            carrier = "ソフトバンク"
        elif tag.strip().lower() == "au":
            carrier = "au"
        rest = name[m.end():].strip()
    if not carrier:
        if re.search(r"国内版\s*SIMフリー|量販版|SIMフリー", name):
            carrier = "SIMフリー"
        elif re.search(r"ドコモ|docomo", name, re.I):
            carrier = "NTTドコモ"
        elif re.search(r"ソフトバンク|softbank", name, re.I):
            carrier = "ソフトバンク"
        elif re.search(r"(?<![A-Za-z])au(?![A-Za-z])", name, re.I):
            carrier = "au"
    gb = parse_storage_gb(name)
    storage = storage_label(gb)
    mcode = ""
    cm = re.search(r"\b(GA\d[A-Z0-9-]*)\b", name)
    if cm:
        mcode = cm.group(1)
    else:
        toks = re.findall(r"\b([A-Z][A-Z0-9-]{4,})\b", rest)
        if toks:
            mcode = toks[-1]
    return carrier, storage, mcode


# ---------- ラクウル（マスター） ----------
RAKUURU_PART = ("https://raku-uru.sofmap.com/search/contents/"
                "product_list_part.aspx?gid=&pno=%d&keyword=%s"
                "&product_type=ALL&dispcnt=24"
                "&order_by=ORDERLY_DISPLAY_DESC&image=only")
RAKUURU_KEYWORDS = ("Google Pixel", "Pixel 11", "Pixel 10", "Pixel 9",
                    "Pixel 8", "Pixel 7", "Pixel 6", "Pixel 5", "Pixel 4",
                    "Pixel 3")


def parse_rakuuru_page(h):
    """商品ブロック [{jan, rsku, name, maker, release, image}] を返す。"""
    out = []
    for m in re.finditer(
            r'product_detail\.aspx\?rsku=(\d+)&(?:amp;)?jan=(\d+)', h):
        rsku, jan = m.group(1), m.group(2)
        seg = h[m.start():m.start() + 2500]
        name_m = re.search(r'class="product_name">([^<]+)</h4>', seg)
        maker_m = re.search(r'class="result_maker">([^<]*)</p>', seg)
        date_m = re.search(r'発売日：([0-9/]+)', seg)
        img_m = re.search(r'src="(https?://[^"]*product/[^"]+)"', seg)
        name = html_mod.unescape(name_m.group(1)).strip() if name_m else ""
        name = name.replace("　", " ")
        out.append({
            "jan": jan, "rsku": rsku, "name": name,
            "maker": maker_m.group(1).strip() if maker_m else "",
            "release": date_m.group(1) if date_m else "",
            "image": img_m.group(1) if img_m else None,
        })
    seen = {}
    for p in out:
        if p["name"]:
            seen[p["jan"]] = p
    return list(seen.values())


def classify_product(p):
    """(採用なら model_key, 除外なら理由文字列) を返す。"""
    low = p["name"].lower()
    for w in NON_PHONE_WORDS:
        if w in low:
            return None, "non_phone_word:%s" % w
    key = model_key(p["name"])
    if key is None:
        return None, "no_model_match"
    if key not in TARGET_SET:
        return None, "non_target_model:%s" % key
    return key, None


def collect_master(conn, today):
    guard = Guard("rakuuru")
    products = []
    fetched_pages = 0
    aborted = None
    for kw in RAKUURU_KEYWORDS:
        for pno in range(1, 16):
            url = RAKUURU_PART % (pno, urllib.parse.quote(kw))
            try:
                h = guard.fetch(url)
            except AbortSource as e:
                aborted = str(e)
                break
            except Exception as e:
                print("rakuuru: kw=%r page %d FAILED %s" % (kw, pno, e),
                      flush=True)
                break
            page_products = parse_rakuuru_page(h)
            fetched_pages += 1
            print("rakuuru: kw=%r page %d -> %d products"
                  % (kw, pno, len(page_products)), flush=True)
            if not page_products:
                break
            products.extend(page_products)
            time.sleep(INTERVAL)
        if aborted:
            break
    uniq = {p["jan"]: p for p in products}
    products = list(uniq.values())
    phones, excluded = [], {}
    for p in products:
        key, reason = classify_product(p)
        if key:
            p["model_key"] = key
            phones.append(p)
        else:
            excluded[reason] = excluded.get(reason, 0) + 1
    stored = 0
    release_dates = {}
    maker_carrier = {"SoftBank": "ソフトバンク", "au": "au",
                     "NTTドコモ": "NTTドコモ", "ワイモバイル": "ワイモバイル",
                     "GOOGLE(グーグル)": "SIMフリー"}
    for p in phones:
        carrier, storage, mcode = split_product_name(p["name"])
        if not carrier:
            carrier = maker_carrier.get(p["maker"], "")
        series, series_name = SERIES_OF[p["model_key"]]
        conn.execute(
            "INSERT INTO cards (code, name, rarity, series, series_name,"
            " card_code, part, parallel, variant, first_seen, last_seen,"
            " image_url) VALUES (?, ?, NULL, ?, ?, ?, ?, 0, ?, ?, ?, ?)"
            " ON CONFLICT(code) DO UPDATE SET name=excluded.name,"
            " last_seen=excluded.last_seen, image_url=excluded.image_url",
            (p["jan"], p["name"], series, series_name, mcode, carrier,
             storage, today, today, p["image"]))
        if p["release"]:
            d = p["release"].replace("/", "-")
            parts = d.split("-")
            if len(parts) == 3:
                d = "%04d-%02d-%02d" % tuple(int(x) for x in parts)
            release_dates[p["jan"]] = d
        stored += 1
    conn.commit()
    os.makedirs(RAW_DIR, exist_ok=True)
    with open(os.path.join(RAW_DIR, "rakuuru_products.json"), "w",
              encoding="utf-8") as f:
        json.dump(phones, f, ensure_ascii=False, indent=1)
    with open(os.path.join(BASE, "data", "release_dates.json"), "w",
              encoding="utf-8") as f:
        json.dump(release_dates, f, ensure_ascii=False, indent=1,
                  sort_keys=True)
    excl_note = "; ".join("%s=%d" % (k, v)
                          for k, v in sorted(excluded.items()))
    note = "phones=%d excluded=%d [%s]" % (
        len(phones), sum(excluded.values()), excl_note)
    if aborted:
        note = "ABORTED %s / " % aborted + note
    record_run(conn, today, "master_rakuuru", len(products), stored, note)
    print("master: fetched=%d stored=%d excluded=%s"
          % (len(products), stored, excluded), flush=True)
    return phones


# ---------- Yahoo!フリマ ----------
FURIMA_SEARCH = "https://paypayfleamarket.yahoo.co.jp/search/"
ACCESSORY_WORDS = ("ケース", "フィルム", "ガラス", "カバー", "充電器",
                   "ケーブル", "バンド", "ストラップ", "イヤホン", "保護",
                   "レンズ", "スタンド", "シール", "スキン", "アダプタ",
                   "ホルダー", "ポーチ", "リング", "ジャンク", "故障",
                   "画面割れ", "部品取り", "空き箱", "モックアップ",
                   "模型", "バンパー", "case", "スマホケース")


def parse_furima_items(h):
    items = {}
    for im in re.finditer(
            r'\{"id":"(z\d+)","title":"((?:[^"\\]|\\.)*)","price":(\d+)',
            h):
        title = im.group(2)
        if "\\u" in title:
            title = re.sub(r"\\u([0-9a-fA-F]{4})",
                           lambda m: chr(int(m.group(1), 16)), title)
            title = title.replace('\\"', '"')
        items[im.group(1)] = (title, int(im.group(3)))
    return items


def query_name(key, storage):
    """フリマ検索クエリ名: 'Pixel 9 Pro XL 128GB' 形式。"""
    name = key.replace("google ", "").title()
    name = name.replace("(5g)", "(5G)")
    name = re.sub(r"\bXl\b", "XL", name)
    name = re.sub(r"\b(\d+)A\b", r"\1a", name)
    return ("%s %s" % (name, storage)).strip()


def title_model_storage(title):
    """フリマ出品タイトル → (model_key, storage_gb)。"""
    t = re.sub(r"[\s　]", "", title.lower())
    key = model_key(title)
    gb = None
    m = re.search(r"(\d+)(gb|tb)", t)
    if m:
        gb = int(m.group(1)) * (1024 if m.group(2) == "tb" else 1)
    return key, gb


def collect_furima(conn, today):
    guard = Guard("furima", deny_limit=3, err_limit=6)
    cards = conn.execute(
        "SELECT code, name, variant FROM cards").fetchall()
    groups = {}  # (model_key, storage_label) -> [code]
    for code, name, variant in cards:
        key = model_key(name)
        if not key:
            continue
        groups.setdefault((key, variant or ""), []).append(code)
    group_keys = sorted(groups.keys())
    print("furima: %d groups" % len(group_keys), flush=True)
    match_order = sorted(
        group_keys,
        key=lambda g: len(g[0].replace(" ", "")) + len(g[1]), reverse=True)
    all_items = {}
    failed_queries = []
    aborted = None
    for key, storage in group_keys:
        q = query_name(key, storage)
        h = None
        try:
            h = guard.fetch(FURIMA_SEARCH + urllib.parse.quote(q))
        except AbortSource as e:
            aborted = str(e)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("furima: %r 429, backoff 40s" % q, flush=True)
                time.sleep(40)
                try:
                    h = guard.fetch(FURIMA_SEARCH + urllib.parse.quote(q))
                except Exception as e2:
                    print("furima: query %r FAILED %s" % (q, e2),
                          flush=True)
                    failed_queries.append(q)
            else:
                print("furima: query %r FAILED %s" % (q, e), flush=True)
                failed_queries.append(q)
        except Exception as e:
            print("furima: query %r FAILED %s" % (q, e), flush=True)
            failed_queries.append(q)
        if h is None:
            time.sleep(INTERVAL)
            continue
        found = parse_furima_items(h)
        for iid, tp in found.items():
            all_items[iid] = tp
        print("furima: %r -> %d items" % (q, len(found)), flush=True)
        time.sleep(INTERVAL)
    group_prices = {g: [] for g in group_keys}
    for _id, (title, price) in all_items.items():
        if price < 3000:
            continue  # 本体ではあり得ない価格帯（小物・部品）を除外
        low = title.lower()
        if any(w in title or w in low for w in ACCESSORY_WORDS):
            continue
        tkey, tgb = title_model_storage(title)
        if not tkey:
            continue
        owner = None
        for g in match_order:
            if g[0] != tkey:
                continue
            if g[1]:
                if tgb is None or parse_storage_gb(g[1]) != tgb:
                    continue
            owner = g
            break
        if owner:
            group_prices[owner].append(price)
    stored_cards = 0
    empty_groups = []
    for g in group_keys:
        sel = group_prices[g]
        codes = groups[g]
        if not sel:
            empty_groups.append(query_name(g[0], g[1]))
            continue
        mean = round(statistics.mean(sel))
        median = int(statistics.median(sel))
        lowest = min(sel)
        for code in codes:
            conn.execute(
                "INSERT OR REPLACE INTO furima_stats"
                " (code, date, mean, median, count, min)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (code, today, mean, median, len(sel), lowest))
            conn.execute(
                "INSERT OR REPLACE INTO prices"
                " (code, source, date, price, stock)"
                " VALUES (?, 'furima', ?, ?, NULL)", (code, today, median))
            stored_cards += 1
        print("furima: %s matched=%d median=%d -> %d cards"
              % (query_name(g[0], g[1]), len(sel), median, len(codes)),
              flush=True)
    conn.commit()
    note = ("groups=%d empty=%d failed_queries=%d [%s]"
            % (len(group_keys), len(empty_groups), len(failed_queries),
               ",".join(failed_queries[:10])))
    if aborted:
        note = "ABORTED %s / " % aborted + note
    record_run(conn, today, "furima", len(all_items), stored_cards, note)
    print("furima: items=%d stored_cards=%d empty=%d failed=%d"
          % (len(all_items), stored_cards, len(empty_groups),
             len(failed_queries)), flush=True)


def main():
    import sqlite3
    today = time.strftime("%Y-%m-%d")
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "master"):
        collect_master(conn, today)
    if which in ("all", "furima"):
        collect_furima(conn, today)
    if which in ("all", "sale"):
        # 販売出典追加（にこスマ／ラクマ／ヤフオク）。失敗しても本体は続行
        try:
            import collect_sale
            collect_sale.collect_sale(conn, today)
        except Exception as e:
            print("sale: FAILED %s" % e, flush=True)
    n = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    p = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM prices").fetchone()[0]
    print("DB: cards=%d priced_cards=%d" % (n, p), flush=True)
    conn.close()


if __name__ == "__main__":
    main()
