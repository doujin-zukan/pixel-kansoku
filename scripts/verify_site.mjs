// Pixel観測所 ステージング検証（生成後に実行する）
// 使い方: node scripts/generate_site.mjs && node scripts/verify_site.mjs
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const DIST = path.join(BASE, "site-build", "dist");
const htmlFiles = [];
const walk = (dir) => {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p);
    else if (e.name.endsWith(".html")) htmlFiles.push(p);
  }
};
walk(DIST);
// 親ディレクトリ403対策のリダイレクト用フォールバック（meta refreshのみ、
// 広告・ナビなし、sitemap非掲載）は通常ページではないため全ページ検査から除外する。
const redirectStubs = htmlFiles.filter((f) =>
  /http-equiv="refresh"/.test(fs.readFileSync(f, "utf8")));
for (const f of redirectStubs) htmlFiles.splice(htmlFiles.indexOf(f), 1);

let fail = 0;
const check = (label, cond, extra = "") => {
  console.log(`${cond ? "PASS" : "FAIL"} ${label}${extra ? " " + extra : ""}`);
  if (!cond) fail++;
};
const count = (re) => htmlFiles.filter((f) =>
  re.test(fs.readFileSync(f, "utf8"))).length;
const n = htmlFiles.length;

check("生成ページ数", n > 0, `${n}ページ`);
check("親ディレクトリ用リダイレクトstub存在", redirectStubs.length >= 1,
  redirectStubs.map((f) => path.relative(DIST, f)).join(","));
check("手動広告スロット（div.ad-slot）全ページ", count(/class="ad-slot[ "]/) === n);
check("スロットID 9533069498 全ページ", count(/data-ad-slot="9533069498"/) === n);
check("手動広告ちょうど1枠 全ページ", htmlFiles.every((f) => (fs.readFileSync(f, "utf8").match(/data-ad-slot=/g) || []).length === 1));
check("発行者 ca-pub-9549524315892885 全ページ",
  count(/ca-pub-9549524315892885/) === n);
check("auto+全幅レスポンシブ 全ページ",
  count(/data-ad-format="auto" data-full-width-responsive="true"/) === n);
check("ヘッダー追従なし（position:sticky 0件）",
  count(/position:\s*sticky/) === 0);
check("下部固定ナビ 全ページ", count(/class="bottom-nav"/) === n);
check("PWAマニフェスト参照 全ページ", count(/site\.webmanifest/) === n);
check("検索リンク 全ページ", count(/href="\/search\/"/) === n);
check("ポートフォリオリンク 全ページ", count(/href="\/mylist\/"/) === n);
check("未取得ラベルなし",
  count(/価格未取得|掲載中の価格はありません|現在、掲載中の買取価格/) === 0);
for (const f of ["site.webmanifest", "robots.txt", "sitemap.xml", "style.css",
  "assets/app.js", "search/index.html", "mylist/index.html",
  "ranking/index.html", "compare/index.html", "pixel/index.html"]) {
  check(`存在 ${f}`, fs.existsSync(path.join(DIST, f)));
}
const keyFiles = fs.readdirSync(DIST)
  .filter((f) => /^[0-9a-f]{32}\.txt$/.test(f));
check("IndexNowキーファイル", keyFiles.length === 1, keyFiles.join(","));
if (keyFiles.length === 1) {
  const body = fs.readFileSync(path.join(DIST, keyFiles[0]), "utf8").trim();
  check("IndexNowキー内容一致", body === keyFiles[0].replace(".txt", ""));
}
const sitemap = fs.readFileSync(path.join(DIST, "sitemap.xml"), "utf8");
// 404.html は sitemap に載せないため、ページ数-1 と一致するのが正常。
const sitemapN = (sitemap.match(/<url>/g) || []).length;
check("sitemap URL数=ページ数-1（404除く）", sitemapN === n - 1,
  `${sitemapN}/${n}`);
// インラインJSの構文チェック（検索・ポートフォリオ・比較）
for (const rel of ["search/index.html", "mylist/index.html", "compare/index.html"]) {
  const html = fs.readFileSync(path.join(DIST, rel), "utf8");
  let ok = true;
  for (const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) {
    try { new Function(m[1]); } catch (e) { ok = false; console.log(e.message); }
  }
  check(`インラインJS構文 ${rel}`, ok);
}
try {
  new Function(fs.readFileSync(path.join(DIST, "assets/app.js"), "utf8"));
  check("app.js構文", true);
} catch (e) { check("app.js構文", false, e.message); }

console.log(fail ? `\n${fail}件 FAIL` : "\nALL PASS");
process.exit(fail ? 1 : 0);
