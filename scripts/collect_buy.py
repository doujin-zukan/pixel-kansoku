#!/usr/bin/env python3
"""Google Pixel観測所：買取専門店群からの買取価格収集（フェーズ1）。

出典（2026-12-10 実測、research-sources.md 参照）:
  guestmobile ゲストモバイル (guestmobile.jp)
              キャリア別価格表。「Google / Pixel」セクション。
              色:JAN対応あり → JAN直接照合。未使用品/中古品の2価格。
  keitaispace 携帯空間 (keitaispace.co.jp)
              機種別シリーズページ（Pixel 6a以降）。未開封/未使用価格＋
              中古上限（～表記）。JAN欄は空のため機種名＋容量で照合。
  linxas      リンクサス買取 (linx-as.co.jp)
              ブランドページ＋機種別サブページの価格表。
              新品単一値＋中古レンジ（上限を採用）。機種名＋容量＋版で照合。
  rakuen      買取楽園 (keitairakuen.com)
              WooCommerce。google_simfree カテゴリ。商品名にJAN明記。
  mobileone   ドラゴンモバイル (mobileone.co.jp)
              サイト内検索。JAN(12桁UPC表記あり)＋新品/中古の2価格。
  rudeya      買取ルデヤ (kaitori-rudeya.com)
              Googleカテゴリ(172)。個別ページにJANと買取価格。
  prodig      PRODIG (kaitori.prodig.co.jp) ※追加候補
              機種別記事の容量×状態価格表。サイトマップから記事を特定。
  yth         スマホ買取のYTH (smartphone-kaitorisatei.com) ※追加候補
              機種×容量ページの「未使用品 最大」「キズなし 最大」。

価格の保存先は prices テーブル。状態の区別は source 名で分ける:
  {shop}        新品/未開封/未使用の上限買取価格
  {shop}_used   中古の上限買取価格

各出典には打ち切りガード（Guard）を標準装備する。403・例外が連続
したらその出典を打ち切り、runs に ABORTED を記録して他を続行する。
"""
import html as html_mod
import os
import re
import sqlite3
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import (AbortSource, Guard, INTERVAL, TARGET_MODELS,  # noqa: E402
                     model_key, parse_storage_gb, record_run as _record_run)
import db_io  # noqa: E402

TODAY = time.strftime("%Y-%m-%d")

# ---------- 未照合の監査記録（2026-12-13 型番パース失敗PDCA） ----------
# JAN/機種名がマスターに当たらなかった商品を無言で捨てず、出典ごとの
# runs note に件数と実例（JAN・商品名）を残す。
_AUDIT_MATCHER = [None]


def _set_audit_matcher(mt):
    _AUDIT_MATCHER[0] = mt


def record_run(conn, today, source, fetched, stored, note=""):
    mt = _AUDIT_MATCHER[0]
    if mt is not None:
        note = note + mt.unmatched_note()
    return _record_run(conn, today, source, fetched, stored, note)



def unescape(s):
    return html_mod.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def yen(s):
    m = re.search(r"([0-9,]+)", s or "")
    return int(m.group(1).replace(",", "")) if m else None


def norm_jan(j):
    return (j or "").strip().lstrip("0")


# ---------- 照合ヘルパ ----------
class Matcher:
    def __init__(self, conn):
        self.reset_audit()
        self.by_jan = {}
        self.cards = []
        for code, name, part, variant in conn.execute(
                "SELECT code, name, part, variant FROM cards"):
            self.by_jan[norm_jan(code)] = code
            self.cards.append({
                "code": code, "name": name, "part": part or "",
                "variant": variant or "", "key": model_key(name)})

    def reset_audit(self):
        self._unmatched_jans = set()
        self._unmatched_names = set()
        self._ambiguous_names = set()

    def unmatched_note(self):
        note = (" unmatched_jan=%d [%s] unmatched_name=%d [%s] "
                "ambiguous_name=%d [%s]"
                % (len(self._unmatched_jans),
                   ",".join(sorted(self._unmatched_jans)[:20]),
                   len(self._unmatched_names),
                   ";".join(sorted(self._unmatched_names)[:10]),
                   len(self._ambiguous_names),
                   ";".join(sorted(self._ambiguous_names)[:10])))
        if self._unmatched_jans or self._unmatched_names:
            print("WARN unmatched:%s" % note, file=sys.stderr, flush=True)
        self.reset_audit()
        return note

    def jan(self, jan, audit=True):
        code = self.by_jan.get(norm_jan(jan))
        if not code and audit:
            self._unmatched_jans.add(str(jan))
        return code

    def by_name(self, shop_name, *args, **kwargs):
        codes, amb = self._by_name(shop_name, *args, **kwargs)
        if amb:
            self._ambiguous_names.add(str(shop_name)[:80])
        elif not codes:
            self._unmatched_names.add(str(shop_name)[:80])
        return codes, amb

    def _by_name(self, shop_name, carrier=None, storage_gb=None):
        """機種名（+キャリア+容量GB）で候補JANを返す。

        戻り値 (codes, ambiguous)。容量が特定できないのに複数容量の
        候補が残る場合は ambiguous=True で空リストを返す。
        """
        key = model_key(shop_name)
        if not key:
            return [], False
        cands = [c for c in self.cards if c["key"] == key]
        if carrier:
            c2 = [c for c in cands if c["part"] == carrier]
            if c2:
                cands = c2
        if storage_gb:
            c2 = [c for c in cands
                  if parse_storage_gb(c["variant"]) == storage_gb]
            if c2:
                cands = c2
            else:
                return [], False
        variants = {c["variant"] for c in cands}
        if len(variants) > 1:
            return [], True
        return [c["code"] for c in cands], False


def storage_of(name):
    return parse_storage_gb((name or "").upper())


def carrier_of(name):
    n = name or ""
    if re.search(r"量販版|国内版|SIMフリー|simfree", n, re.I):
        return "SIMフリー"
    if re.search(r"ドコモ|docomo", n, re.I):
        return "NTTドコモ"
    if re.search(r"ソフトバンク|softbank", n, re.I):
        return "ソフトバンク"
    if re.search(r"(?<![A-Za-z])au(?![A-Za-z])", n, re.I):
        return "au"
    return None


def save_prices(conn, rows, source):
    n = 0
    seen = {}
    for code, price in rows:
        if not code or not price:
            continue
        seen[code] = price
    for code, price in seen.items():
        conn.execute(
            "INSERT OR REPLACE INTO prices (code, source, date, price, stock)"
            " VALUES (?, ?, ?, ?, NULL)", (code, source, TODAY, price))
        n += 1
    conn.commit()
    return n


# ---------- ゲストモバイル ----------
GUEST_PAGES = [
    "https://www.guestmobile.jp/simフリー買取価格/",
    "https://www.guestmobile.jp/simフリー買取価格旧機種/",
    "https://www.guestmobile.jp/au買取価格/",
    "https://www.guestmobile.jp/au-uq買取価格旧機種/",
    "https://www.guestmobile.jp/docomo買取価格/",
    "https://www.guestmobile.jp/nttdocomo買取価格旧機種/",
    "https://www.guestmobile.jp/sb買取価格/",
]


def collect_guestmobile(conn, mt):
    guard = Guard("guestmobile")
    pages = [urllib.parse.quote(u, safe=":/") for u in GUEST_PAGES]
    new_rows, used_rows = [], []
    fetched = 0
    for url in pages:
        h = guard.fetch(url)
        time.sleep(INTERVAL)
        secs = re.split(r'<th[^>]*colspan="2"[^>]*>', h)
        for sec in secs:
            head = unescape(sec[:200])
            if "Google" not in head and "Pixel" not in head:
                continue
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", sec, re.S):
                cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
                if len(cells) < 4:
                    continue
                detail = unescape(cells[1])
                jans = re.findall(r"(\d{12,13})", detail)
                if not jans:
                    continue
                fetched += 1
                newp = yen(unescape(cells[2]))
                usedp = yen(unescape(cells[3]))
                for jan in jans:
                    code = mt.jan(jan)
                    if not code:
                        continue
                    if newp:
                        new_rows.append((code, newp))
                    if usedp:
                        used_rows.append((code, usedp))
    stored = save_prices(conn, new_rows, "guestmobile")
    stored += save_prices(conn, used_rows, "guestmobile_used")
    record_run(conn, TODAY, "guestmobile", fetched, stored,
               "JAN直接照合(色:JAN対応)。未使用品/中古品の2価格。"
               "対象ページ %d件" % len(pages))
    return fetched, stored


# ---------- 携帯空間 ----------
KEITAISPACE_SE = [625, 626, 627, 628,          # Pixel 11 系
                  85, 86, 87, 88, 152,          # Pixel 10 系
                  89, 90, 91, 92, 93,           # Pixel 9 系
                  159, 160, 161,                # Pixel 8 系
                  169, 170, 171, 172]           # Pixel 7 系・6a


def collect_keitaispace(conn, mt):
    guard = Guard("keitaispace")
    new_rows, used_rows = [], []
    fetched = amb = 0
    for se in KEITAISPACE_SE:
        h = guard.fetch("https://www.keitaispace.co.jp/product/?se=%d" % se)
        time.sleep(INTERVAL)
        for m in re.finditer(
                r'<div class="product-card">(.*?)<div class="product-actions">',
                h, re.S):
            seg = m.group(1)
            nm = re.search(r'product-name">(.*?)</div>', seg, re.S)
            if not nm:
                continue
            name = unescape(nm.group(1))
            fetched += 1
            codes, is_amb = mt.by_name(
                name, carrier=carrier_of(name),
                storage_gb=storage_of(name))
            if is_amb:
                amb += 1
                continue
            if not codes:
                continue
            newm = re.search(
                r'price_pro_news">.*?<span[^>]*>([0-9,]+)円', seg, re.S)
            usedm = re.search(
                r'price_pro_old">.*?<span[^>]*>～?([0-9,]+)円', seg, re.S)
            for code in codes:
                if newm:
                    new_rows.append((code, yen(newm.group(1))))
                if usedm:
                    used_rows.append((code, yen(usedm.group(1))))
    stored = save_prices(conn, new_rows, "keitaispace")
    stored += save_prices(conn, used_rows, "keitaispace_used")
    record_run(conn, TODAY, "keitaispace", fetched, stored,
               "機種名+容量照合。曖昧(複数容量) %d件は除外" % amb)
    return fetched, stored


# ---------- リンクサス買取 ----------
LINXAS_SUBS = ["pixel3a", "pixel3axl", "pixel4", "pixel4a", "pixel4a5g",
               "pixel4xl", "pixel5", "pixel5a5g", "pixel6", "pixel6a",
               "pixel6pro", "pixel7", "pixel7a", "pixel7pro", "pixel8",
               "pixel8a", "pixel8pro", "pixel9", "pixel9a", "pixel9pro",
               "pixel9profold", "pixel9proxl", "pixel10", "pixel10pro",
               "pixel10profold", "pixel10proxl", "pixel11", "pixel11pro",
               "pixel11profold", "pixel11proxl", "pixelfold"]
LINXAS_PAGES = (["https://linx-as.co.jp/services/brand/pixel"] +
                ["https://linx-as.co.jp/services/brand/pixel/" + s
                 for s in LINXAS_SUBS])


def collect_linxas(conn, mt):
    guard = Guard("linxas")
    new_rows, used_rows = [], []
    fetched = amb = skip = 0
    seen_types = set()
    for url in LINXAS_PAGES:
        try:
            h = guard.fetch(url)
        except AbortSource:
            raise
        except Exception as e:
            print("linxas: %s FAILED %s" % (url, e), flush=True)
            continue
        time.sleep(INTERVAL)
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            tm = re.search(r'class="type">(.*?)</div>', tr, re.S)
            if not tm:
                continue
            typ = unescape(tm.group(1))
            sm = re.search(r'class="store">(.*?)</div>', tr, re.S)
            store = unescape(sm.group(1)) if sm else ""
            newm = re.search(r'semantic-new-price-cell.*?class="big">'
                             r"([0-9,]+)", tr, re.S)
            oldm = re.search(r'semantic-old-price-cell(.*?)</td>', tr, re.S)
            key = (store, typ)
            if key in seen_types:
                continue
            seen_types.add(key)
            fetched += 1
            if re.search(r"グローバル版|海外版|mineo", typ):
                skip += 1
                continue
            carrier = carrier_of(typ)
            if "全キャリア" in store or "全キャリア" in typ:
                carrier = None
            codes, is_amb = mt.by_name(
                typ, carrier=carrier, storage_gb=storage_of(typ))
            if is_amb:
                amb += 1
                continue
            if not codes:
                continue
            nums = []
            if newm:
                nums.append(yen(newm.group(1)))
            if oldm:
                old_txt = unescape(oldm.group(1)).split("ジャンク")[0]
                nums += [int(x.replace(",", "")) for x in
                         re.findall(r"([0-9,]+)\s*円", old_txt)]
            nums = [n for n in nums if n]
            if not nums:
                continue
            for code in codes:
                new_rows.append((code, nums[0]))
                if len(nums) > 1:
                    used_rows.append((code, max(nums[1:])))
    stored = save_prices(conn, new_rows, "linxas")
    stored += save_prices(conn, used_rows, "linxas_used")
    record_run(conn, TODAY, "linxas", fetched, stored,
               "機種名+容量+版で照合。曖昧 %d件・対象外版 %d件を除外"
               % (amb, skip))
    return fetched, stored


# ---------- 買取楽園 ----------
RAKUEN_CATS = [
    "https://www.keitairakuen.com/product-category/keitai/simfree/google_simfree/",
]


def collect_rakuen(conn, mt):
    # 一覧の電話商品タイトルに JAN は無く（JAN明記は一部商品のみ）、
    # 「キャリア版同額」表記のため機種名＋容量で照合する。
    guard = Guard("rakuen")
    rows, fetched, amb = [], 0, 0
    for cat in RAKUEN_CATS:
        for page in range(1, 9):
            url = cat if page == 1 else cat + "page/%d/" % page
            try:
                h = guard.fetch(url)
            except AbortSource:
                raise
            except Exception:
                break
            time.sleep(INTERVAL)
            titles = list(re.finditer(
                r'woocommerce-loop-product__title">(.*?)</p>', h, re.S))
            if not titles:
                break
            new_items = 0
            for tm in titles:
                title = unescape(tm.group(1))
                if not model_key(title):
                    continue
                it = h[tm.start():tm.start() + 3000]
                pm = re.search(r'woocommerce-Price-amount[^>]*><bdi>(.*?)</bdi>',
                               it, re.S)
                if not pm:
                    continue
                new_items += 1
                fetched += 1
                codes, is_amb = mt.by_name(
                    title, storage_gb=storage_of(title))
                if is_amb:
                    amb += 1
                    continue
                for code in codes:
                    rows.append((code, yen(pm.group(1))))
            if new_items == 0:
                break
    stored = save_prices(conn, rows, "rakuen")
    record_run(conn, TODAY, "rakuen", fetched, stored,
               "機種名+容量照合(キャリア版同額表記)。曖昧 %d件は除外" % amb)
    return fetched, stored


# ---------- ドラゴンモバイル ----------
MOBILEONE_WORDS = ["Pixel", "Pixel 11", "Pixel 10", "Pixel 9", "Pixel 8",
                   "Pixel 7", "Pixel 6", "Pixel 5", "Pixel 4", "Pixel 3"]


def collect_mobileone(conn, mt):
    guard = Guard("mobileone")
    new_rows, used_rows = [], []
    fetched = amb = 0
    seen = set()
    pat = re.compile(
        r'<div class="splist">\s*JAN: ([^<]+)</div>\s*'
        r'<div class="splist1">\s*([^<]+)</div>.*?'
        r'新品</font>\s*¥([0-9,]+).*?中古</font>\s*¥([0-9,]+)', re.S)
    for word in MOBILEONE_WORDS:
        h = guard.fetch("https://mobileone.co.jp/sell.html?cat1=140&words=%s"
                        % urllib.parse.quote(word))
        time.sleep(INTERVAL)
        for m in pat.finditer(h):
            jan_kw = re.sub(r"\s+", "", m.group(1))
            name = re.sub(r"\s+", " ", m.group(2)).strip()
            newp, usedp = yen(m.group(3)), yen(m.group(4))
            key = (name, newp, usedp)
            if key in seen:
                continue
            seen.add(key)
            fetched += 1
            codes = []
            if re.fullmatch(r"\d{12,13}", jan_kw) and mt.jan(jan_kw, audit=False):
                codes = [mt.jan(jan_kw)]
            else:
                codes, is_amb = mt.by_name(
                    name, carrier=carrier_of(name),
                    storage_gb=storage_of(name))
                if is_amb:
                    amb += 1
                    continue
            for code in codes:
                if newp:
                    new_rows.append((code, newp))
                if usedp:
                    used_rows.append((code, usedp))
    stored = save_prices(conn, new_rows, "mobileone")
    stored += save_prices(conn, used_rows, "mobileone_used")
    record_run(conn, TODAY, "mobileone", fetched, stored,
               "サイト内検索(words)で収集。JAN優先照合。曖昧 %d件は除外"
               % amb)
    return fetched, stored


# ---------- 買取ルデヤ ----------
RUDEYA_CAT = 172  # Google (グーグル)


def collect_rudeya(conn, mt):
    guard = Guard("rudeya")
    rows, fetched = [], 0
    ids = []
    for page in range(1, 11):
        url = ("https://kaitori-rudeya.com/category/detail/%d" % RUDEYA_CAT
               if page == 1 else
               "https://kaitori-rudeya.com/category/detail/%d?page=%d"
               % (RUDEYA_CAT, page))
        h = guard.fetch(url)
        time.sleep(INTERVAL)
        found = re.findall(r"/product/item/(\d+)", h)
        new_ids = [i for i in dict.fromkeys(found) if i not in ids]
        if not new_ids:
            break
        ids += new_ids
    for iid in ids:
        h = guard.fetch("https://kaitori-rudeya.com/product/item/%s" % iid)
        time.sleep(INTERVAL)
        fetched += 1
        jm = re.search(r"JANコード\D{0,30}(\d{12,13})", unescape(h))
        pm = None
        lm = re.search(r'product-price-label">買取価格', h)
        if lm:
            pm = re.search(r"¥\s*([0-9,]+)",
                           unescape(h[lm.start():lm.start() + 800]))
        if not jm or not pm:
            continue
        code = mt.jan(jm.group(1))
        if code:
            rows.append((code, yen(pm.group(1))))
    stored = save_prices(conn, rows, "rudeya")
    record_run(conn, TODAY, "rudeya", fetched, stored,
               "JAN直接照合。価格は商品単位(状態は商品ページの商品状態)")
    return fetched, stored


# ---------- PRODIG（追加候補） ----------
PRODIG_URLS = [
    "https://kaitori.prodig.co.jp/column/pixel8-pro-512gb-simfree",
    "https://kaitori.prodig.co.jp/column/pixel-9-kaitori-souba",
    "https://kaitori.prodig.co.jp/column/pixel-8-pro-kaitori-souba",
    "https://kaitori.prodig.co.jp/column/google-pixel-kaitori",
    "https://kaitori.prodig.co.jp/column/pixel-9-pro-kaitori-souba",
    "https://kaitori.prodig.co.jp/smartphone/android/pixel",
]


def collect_prodig(conn, mt):
    guard = Guard("prodig")
    new_rows, used_rows = [], []
    fetched = amb = 0
    for url in PRODIG_URLS:
        try:
            h = guard.fetch(url)
        except AbortSource:
            raise
        except Exception as e:
            print("prodig: %s FAILED %s" % (url, e), flush=True)
            continue
        time.sleep(INTERVAL)
        txt = re.sub(r"\s+", " ", unescape(h))
        blocks = re.finditer(
            r"(Pixel\s*[0-9][^()]{0,40}?)\(\s*(\d+)\s*(GB|TB)\s*\)"
            r"(.*?)(?=Pixel\s*[0-9][^()]{0,40}?\(|関連記事|$)", txt)
        for b in blocks:
            model_part, num, unit, body = b.groups()
            fetched += 1
            gb = int(num) * (1024 if unit == "TB" else 1)
            newm = re.search(r"未使用Sランク\s*¥\s*([0-9,]+)", body)
            usedm = re.search(r"美品Aランク\s*¥\s*([0-9,]+)", body)
            if not newm and not usedm:
                continue
            codes, is_amb = mt.by_name("Google " + model_part,
                                       storage_gb=gb)
            if is_amb:
                amb += 1
                continue
            for code in codes:
                if newm:
                    new_rows.append((code, yen(newm.group(1))))
                if usedm:
                    used_rows.append((code, yen(usedm.group(1))))
    stored = save_prices(conn, new_rows, "prodig")
    stored += save_prices(conn, used_rows, "prodig_used")
    record_run(conn, TODAY, "prodig", fetched, stored,
               "記事内価格表(未使用S/美品A)。対象記事 %d件・曖昧 %d件"
               % (len(PRODIG_URLS), amb))
    return fetched, stored


# ---------- スマホ買取のYTH（追加候補） ----------
YTH_SLUGS = ["googlepixel5", "googlepixel6", "googlepixel6a",
             "googlepixel6pro", "googlepixel7", "googlepixel7a",
             "googlepixel7pro", "googlepixel8", "googlepixel8a",
             "googlepixel8pro", "googlepixel9", "googlepixel9a",
             "googlepixel9pro", "googlepixel9proxl", "googlepixel9profold",
             "googlepixel10", "googlepixel10a", "googlepixel10pro",
             "googlepixel10proxl", "googlepixel10profold",
             "googlepixel11", "googlepixel11pro", "googlepixel11proxl",
             "googlepixel11profold", "googlepixelfold"]


def collect_yth(conn, mt):
    # 実ページは /android/googlepixel/<世代>/<機種>/<容量>/ の階層構造。
    # ハブから機種ページを列挙し、容量ページの価格表を商品名で照合する。
    guard = Guard("yth")
    new_rows, used_rows = [], []
    fetched = amb = miss = 0
    hub = guard.fetch("https://smartphone-kaitorisatei.com/android/"
                      "googlepixel/")
    time.sleep(INTERVAL)
    model_urls = sorted(set(re.findall(
        r'href="(https://smartphone-kaitorisatei\.com/android/'
        r'googlepixel[a-z0-9]*/)"', hub)))
    model_urls = [u for u in model_urls
                  if "/en/" not in u and not u.endswith("googlepixel/")]
    print("yth: %d model pages" % len(model_urls), flush=True)
    price_pat = re.compile(
        r"未使用品\s+最大\s+([0-9,]+)\s*円\s+キズなし\s+最大\s+([0-9,]+)\s*円")
    for murl in model_urls:
        try:
            h = guard.fetch(murl)
        except AbortSource:
            raise
        except Exception as e:
            print("yth: %s FAILED %s" % (murl, e), flush=True)
            continue
        time.sleep(INTERVAL)
        var_urls = sorted(set(re.findall(
            r'href="(https://smartphone-kaitorisatei\.com/android/'
            r'googlepixel/[a-z0-9/]+/\d+gb/)"', h)))
        if not var_urls:
            var_urls = [murl]
        for vurl in var_urls:
            try:
                vh = h if vurl == murl else guard.fetch(vurl)
            except AbortSource:
                raise
            except Exception as e:
                print("yth: %s FAILED %s" % (vurl, e), flush=True)
                continue
            if vurl != murl:
                time.sleep(INTERVAL)
            names = [n for n in re.findall(
                r'"name":"(Google Pixel[^"]+)"', vh)
                if re.search(r"\d+\s*(GB|TB)", n) and "\\" not in n]
            txt = re.sub(r"\s+", " ", unescape(vh))
            m = None
            name = None
            if names:
                name = min(names, key=len)
                pos = 0
                while True:
                    idx = txt.find(name, pos)
                    if idx < 0:
                        break
                    m = price_pat.search(txt, idx, idx + 500)
                    if m:
                        break
                    pos = idx + 1
            if not m:
                miss += 1
                continue
            fetched += 1
            codes, is_amb = mt.by_name(name, storage_gb=storage_of(name))
            if is_amb:
                amb += 1
                continue
            for code in codes:
                new_rows.append((code, yen(m.group(1))))
                used_rows.append((code, yen(m.group(2))))
    stored = save_prices(conn, new_rows, "yth")
    stored += save_prices(conn, used_rows, "yth_used")
    record_run(conn, TODAY, "yth", fetched, stored,
               "機種×容量ページ(未使用品/キズなし)。表なし %d件・曖昧 %d件"
               % (miss, amb))
    return fetched, stored


COLLECTORS = [
    ("guestmobile", collect_guestmobile),
    ("keitaispace", collect_keitaispace),
    ("linxas", collect_linxas),
    ("rakuen", collect_rakuen),
    ("mobileone", collect_mobileone),
    ("rudeya", collect_rudeya),
    ("prodig", collect_prodig),
    ("yth", collect_yth),
]


def main():
    targets = sys.argv[1:] or [n for n, _ in COLLECTORS]
    conn = sqlite3.connect(db_io.DB_PATH)
    mt = Matcher(conn)
    _set_audit_matcher(mt)
    print("matcher: %d cards" % len(mt.cards), flush=True)
    for name, fn in COLLECTORS:
        if name not in targets:
            continue
        mt.reset_audit()
        try:
            fetched, stored = fn(conn, mt)
            print("%s: fetched=%d stored=%d" % (name, fetched, stored),
                  flush=True)
        except AbortSource as e:
            print("%s: ABORTED %s" % (name, e), flush=True)
            record_run(conn, TODAY, name, 0, 0, "ABORTED: %s" % e)
        except Exception as e:
            print("%s: ERROR %r" % (name, e), flush=True)
            record_run(conn, TODAY, name, 0, 0, "ERROR: %r" % e)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
