#!/usr/bin/env python3
"""Google Pixel観測所フェーズ1収集（マスター＋フリマ）。

出典（2026-12-10 実測、research-sources.md 参照）:
  - master: ソフマップ買取「ラクウル」(raku-uru.sofmap.com) の
    Pixel キーワード検索。JAN単位でマスター化する（モトローラと同方式）。
    買取価格は画像化されているため価格は取らない（マスター専用）。
  - furima: Yahoo!フリマ (paypayfleamarket.yahoo.co.jp) の出品中相場。
    埋め込み JSON 正規表現で抽出する（モトローラと同一手法）。
    Pixel は容量で価格が大きく変わるため、機種×容量グループで集計する。

厳密フィルタ: 対象機種（日本発売 Pixel 3以降＋将来世代）に model_key が
一致し、非電話語を含まない商品だけを採用する。除外は理由別件数に加え
JAN・商品名まで runs に残す（無言で捨てない・2026-12-13 PDCA）。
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
    "google pixel 11 pro fold", "google pixel 11a",
]
TARGET_SET = set(TARGET_MODELS)

SERIES_OF = {}
for _k in TARGET_MODELS:
    _m = re.search(r"pixel (\d+)", _k)
    _gen = _m.group(1) if _m else "7"  # Fold(初代) は 7 世代
    SERIES_OF[_k] = ("pixel" + _gen, "Google Pixel " + _gen)


def series_of(key):
    if key in SERIES_OF:
        return SERIES_OF[key]
    m = re.search(r"pixel (\d+)", key or "")
    gen = m.group(1) if m else "7"
    return ("pixel" + gen, "Google Pixel " + gen)


def is_target_model(key):
    """既知34機種＋将来世代（Pixel 12以降・11a等）を対象にする。

    固定リストだけで弾くと新機種が無言で欠落する
    （ラブカ LL! 同型・2026-12-13 PDCA）。
    """
    if not key:
        return False
    if key in TARGET_SET:
        return True
    m = re.match(r"google pixel (\d+)(a| pro| pro xl| pro fold| xl)?$",
                 key)
    return bool(m and int(m.group(1)) >= 11)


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
        # "PIXEL7" のような機種名トークンを型番として拾わない
        # （型番欄の誤表示・2026-12-13 PDCA）。数字を含む実型番のみ。
        toks = [x for x in re.findall(r"\b([A-Z][A-Z0-9-]{4,})\b", rest)
                if any(ch.isdigit() for ch in x)
                and not re.match(r"PIXEL\d", x)]
        if toks:
            mcode = toks[-1]
    return carrier, storage, mcode


# ---------- ラクウル（マスター） ----------
RAKUURU_PART = ("https://raku-uru.sofmap.com/search/contents/"
                "product_list_part.aspx?gid=&pno=%d&keyword=%s"
                "&product_type=ALL&dispcnt=24"
                "&order_by=ORDERLY_DISPLAY_DESC&image=only")
RAKUURU_KEYWORDS = ("Google Pixel", "Pixel 12", "Pixel 11a", "Pixel 11",
                    "Pixel 10", "Pixel 9", "Pixel 8", "Pixel 7", "Pixel 6",
                    "Pixel 5", "Pixel 4", "Pixel 3")


def parse_rakuuru_page(h, stats=None):
    """商品ブロック [{jan, rsku, name, maker, release, image}] を返す。

    パース失敗は無言で捨てず stats["dropped"] に JAN を集計する。
    """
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
            if len(p["jan"]) != 13 and stats is not None:
                stats.setdefault("bad_jan", []).append(p["jan"])
            seen[p["jan"]] = p
        elif stats is not None:
            stats.setdefault("dropped", []).append(p["jan"])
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
    if not is_target_model(key):
        return None, "non_target_model:%s" % key
    return key, None


def collect_master(conn, today):
    guard = Guard("rakuuru")
    products = []
    fetched_pages = 0
    aborted = None
    stats = {}
    truncated = []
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
            page_products = parse_rakuuru_page(h, stats)
            fetched_pages += 1
            print("rakuuru: kw=%r page %d -> %d products"
                  % (kw, pno, len(page_products)), flush=True)
            if pno == 15 and len(page_products) >= 24:
                truncated.append(kw)
            if not page_products:
                break
            products.extend(page_products)
            time.sleep(INTERVAL)
            if len(page_products) < 24:
                break  # 最終ページ（次ページは500になる）
        if aborted:
            break
    uniq = {p["jan"]: p for p in products}
    products = list(uniq.values())
    phones, excluded, excluded_detail = [], {}, []
    for p in products:
        key, reason = classify_product(p)
        if key:
            p["model_key"] = key
            phones.append(p)
        else:
            excluded[reason] = excluded.get(reason, 0) + 1
            excluded_detail.append("%s:%s:%s"
                                   % (reason, p["jan"], p["name"][:60]))
    new_models = sorted({p["model_key"] for p in phones} - TARGET_SET)
    if new_models:
        print("WARN master: new models not in TARGET_MODELS: %s"
              % ",".join(new_models), file=sys.stderr, flush=True)
    stored = 0
    # 既存の発売日を保持してマージする（取得が途中で切れても消さない）
    release_dates = {}
    _rel_path = os.path.join(BASE, "data", "release_dates.json")
    if os.path.exists(_rel_path):
        try:
            with open(_rel_path, encoding="utf-8") as f:
                release_dates = json.load(f)
        except Exception:
            release_dates = {}
    maker_carrier = {"SoftBank": "ソフトバンク", "au": "au",
                     "NTTドコモ": "NTTドコモ", "ワイモバイル": "ワイモバイル",
                     "GOOGLE(グーグル)": "SIMフリー"}
    for p in phones:
        carrier, storage, mcode = split_product_name(p["name"])
        if not carrier:
            carrier = maker_carrier.get(p["maker"], "")
        series, series_name = series_of(p["model_key"])
        conn.execute(
            "INSERT INTO cards (code, name, rarity, series, series_name,"
            " card_code, part, parallel, variant, first_seen, last_seen,"
            " image_url) VALUES (?, ?, NULL, ?, ?, ?, ?, 0, ?, ?, ?, ?)"
            " ON CONFLICT(code) DO UPDATE SET name=excluded.name,"
            " series=excluded.series, series_name=excluded.series_name,"
            " card_code=excluded.card_code, part=excluded.part,"
            " variant=excluded.variant,"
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
    note = ("phones=%d excluded=%d [%s] excluded_detail=[%s] "
            "new_models=[%s] parse_dropped=%d [%s] bad_jan=%d [%s] "
            "truncated_kw=[%s]"
            % (len(phones), sum(excluded.values()), excl_note,
               ";".join(excluded_detail[:20]), ",".join(new_models),
               len(stats.get("dropped", [])),
               ",".join(stats.get("dropped", [])[:20]),
               len(stats.get("bad_jan", [])),
               ",".join(stats.get("bad_jan", [])[:20]),
               ",".join(truncated)))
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
    excl = {"small_price": 0, "accessory": 0, "no_model": 0,
            "no_group": 0}
    for _id, (title, price) in all_items.items():
        if price < 3000:
            excl["small_price"] += 1
            continue  # 本体ではあり得ない価格帯（小物・部品）を除外
        low = title.lower()
        if any(w in title or w in low for w in ACCESSORY_WORDS):
            excl["accessory"] += 1
            continue
        tkey, tgb = title_model_storage(title)
        if not tkey:
            excl["no_model"] += 1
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
        else:
            excl["no_group"] += 1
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
    note = ("groups=%d empty=%d failed_queries=%d [%s] excl=%s"
            % (len(group_keys), len(empty_groups), len(failed_queries),
               ",".join(failed_queries[:10]), excl))
    if aborted:
        note = "ABORTED %s / " % aborted + note
    record_run(conn, today, "furima", len(all_items), stored_cards, note)
    print("furima: items=%d stored_cards=%d empty=%d failed=%d"
          % (len(all_items), stored_cards, len(empty_groups),
             len(failed_queries)), flush=True)


# ---------- 機種画像の自前配信 (selfhost_all, 2026-12-13) ----------
# カード系観測所の方式に準拠。複合キー同定: 保存名は JAN(code) で、
# JAN は機種名+型番(card_code)+キャリア+色/容量を一意に指す。
# 型番単独では扱わない。取得元 image_url はラクウル商品ブロックで
# 商品名と紐付けて保存されたものだけを使うが、実測で別機種の画像
# URL が混入していた (例 Xperia 1 VIII に 1 VII の画像) ため検証する:
#  - URL のファイル名 stem が自分の JAN (または JAN_枝番) なら一致。
#  - stem が別 JAN の場合は、その JAN の商品名から model_key() で
#    機種を同定し、自分の機種と一致する場合のみ採用 (キャリア違い等)。
#  - stem が DB に無い / 別機種の場合は載せず未取得に倒す。
#  - 同一画像が兄弟機種 (Pixel Pro/XL等) で共用されるのは出典の
#    正規仕様のため除外しない (件数のみ記録)。同定は上記stem検証。
# WebP quality=88・解像度維持 (巨大原画のみ長辺1200px上限)。
# 保存は assets/model-img/<JAN>.webp。DB の image_url は取得元として
# 残し、生成器が自前画像を優先・無ければ検証済み外部URLへ倒す。
# Actions では保存画像をその場で commit/push する (ワークフローの
# git add 対象外でも翌日消えないため。失敗しても収集は止めない)。

_MODEL_IMG_DIR = os.path.join(BASE, "assets", "model-img")
_GENERIC_MARKERS = ("coming-soon", "coming_soon", "noimage", "no-image",
                    "no_image", "placeholder")


def _ensure_pillow():
    try:
        from PIL import Image  # noqa: F401
        return True
    except ImportError:
        pass
    import subprocess
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet",
                        "pillow"], timeout=300, check=True)
        from PIL import Image  # noqa: F401
        return True
    except Exception as e:
        print("selfhost_all: Pillow unavailable (%s), skipped" % e,
              file=sys.stderr)
        return False


def _image_stem(url):
    fn = str(url or "").split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    return fn.rsplit(".", 1)[0] if "." in fn else fn


def _validated_image_url(code, name, url, by_code):
    """取得元と機種が一致すると確認できた URL だけ返す。"""
    if not url or not str(url).startswith("http"):
        return None
    if any(m in str(url).lower() for m in _GENERIC_MARKERS):
        return None
    stem = _image_stem(url)
    if stem == code or stem.startswith(str(code) + "_"):
        return url
    src = by_code.get(stem)
    if src and model_key(src[1]) == model_key(name):
        return url
    return None


def _fetch_encode(task):
    code, name, url = task
    import hashlib
    import io
    try:
        req = urllib.request.Request(
            urllib.parse.quote(url, safe=":/?&=%#"),
            headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = resp.read()
    except Exception as e:
        return task, "unresolved", {"last": getattr(e, "code", None)
                                     or str(e)[:60]}
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        return task, "unresolved", {"last": "not-image"}
    w, h = im.size
    if w < 100 or h < 100 or not (0.4 <= w / h <= 2.5):
        return task, "unresolved", {"last": "bad-size %dx%d" % (w, h)}
    digest = hashlib.sha256(data).hexdigest()
    if im.format == "WEBP" and len(data) <= 130000:
        return task, "ok", {"data": data, "w": w, "h": h, "sha": digest}
    rgb = im.convert("RGB")
    if max(rgb.size) > 1200:
        r = 1200 / max(rgb.size)
        rgb = rgb.resize((int(rgb.width * r), int(rgb.height * r)),
                         Image.LANCZOS)
    buf = io.BytesIO()
    rgb.save(buf, "WEBP", quality=88, method=4)
    return task, "ok", {"data": buf.getvalue(), "w": w, "h": h,
                         "sha": digest}


def _git_commit_assets():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    if os.environ.get("SELFHOST_NO_GIT_COMMIT"):
        return
    import subprocess

    def run(*a):
        return subprocess.run(a, cwd=BASE, capture_output=True,
                              text=True, timeout=1800)
    try:
        run("git", "config", "user.name", "github-actions[bot]")
        run("git", "config", "user.email",
            "41898282+github-actions[bot]@users.noreply.github.com")
        run("git", "add", "assets/model-img")
        if run("git", "diff", "--cached", "--quiet").returncode == 0:
            return
        r = run("git", "commit", "-m", "selfhost model images (auto)")
        if r.returncode != 0:
            print("selfhost_all: git commit failed: %s"
                  % (r.stdout + r.stderr)[-500:], file=sys.stderr)
            return
        run("git", "pull", "--rebase", "origin", "main")
        r = run("git", "push", "origin", "HEAD:main")
        print("selfhost_all: git push assets rc=%d" % r.returncode,
              flush=True)
        if r.returncode != 0:
            print((r.stdout + r.stderr)[-500:], file=sys.stderr)
    except Exception as e:
        print("selfhost_all: git commit/push failed (%s)" % e,
              file=sys.stderr)


def selfhost_all(conn, today):
    if not _ensure_pillow():
        return 0
    rows = list(conn.execute(
        "SELECT code, name, image_url FROM cards ORDER BY code"))
    by_code = {r[0]: r for r in rows}
    tasks, kept, rejected = [], 0, []
    for code, name, url in rows:
        fn = os.path.join(_MODEL_IMG_DIR, str(code) + ".webp")
        if os.path.exists(fn) or os.path.exists(fn + ".b64"):
            kept += 1
            continue
        vurl = _validated_image_url(code, name, url, by_code)
        if not vurl:
            if url:
                rejected.append((code, name, url))
            continue
        tasks.append((code, name, vurl))
    print("selfhost_all: targets=%d kept=%d rejected=%d"
          % (len(tasks), kept, len(rejected)), flush=True)
    for code, name, url in rejected[:50]:
        print("selfhost_all: rejected(mismatch/unknown) %s %s %s"
              % (code, name, url), file=sys.stderr)
    os.makedirs(_MODEL_IMG_DIR, exist_ok=True)
    results, unresolved = [], []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    workers = int(os.environ.get("SELFHOST_WORKERS") or 6)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_fetch_encode, t) for t in tasks]
        for fut in as_completed(futs):
            task, status, payload = fut.result()
            if status != "ok":
                unresolved.append((task[0], task[1], payload.get("last")))
            else:
                results.append((task, payload))
    # 同一バイト列が複数機種に跨る件数 (兄弟機種の共用は正規のため
    # 除外はしない。同定の根拠は stem 検証)
    hash_models = {}
    for (code, name, _url), payload in results:
        hash_models.setdefault(payload["sha"], set()).add(model_key(name))
    dup_hash = sum(1 for (code, name, _url), payload in results
                   if len(hash_models[payload["sha"]]) > 1)
    saved = 0
    for (code, name, _url), payload in results:
        path = os.path.join(_MODEL_IMG_DIR, str(code) + ".webp")
        with open(path, "wb") as f:
            f.write(payload["data"])
        saved += 1
    for code, name, why in unresolved[:50]:
        print("selfhost_all: unresolved %s %s (%s)" % (code, name, why),
              file=sys.stderr)
    note = ("saved=%d kept=%d unresolved=%d dup_hash=%d rejected=%d"
            % (saved, kept, len(unresolved), dup_hash, len(rejected)))
    try:
        conn.execute(
            """INSERT INTO runs (date, source, fetched, stored, note)
               VALUES (?, 'selfhost_all', ?, ?, ?)
               ON CONFLICT(date, source) DO UPDATE SET
                 fetched = excluded.fetched,
                 stored = excluded.stored, note = excluded.note""",
            (today, len(tasks), saved, note))
        conn.commit()
    except Exception:
        pass
    print("selfhost_all: " + note, flush=True)
    if saved:
        _git_commit_assets()
    return saved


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
    if which in ("all", "selfhost"):
        try:
            selfhost_all(conn, today)
        except Exception as e:
            print("selfhost_all: FAILED %s" % e, flush=True)
    n = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    p = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM prices").fetchone()[0]
    print("DB: cards=%d priced_cards=%d" % (n, p), flush=True)
    conn.close()


if __name__ == "__main__":
    main()
