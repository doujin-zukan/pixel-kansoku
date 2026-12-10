# Google Pixel買取＆販売価格観測所

https://pixel.kurousagi-investor.com/

日本で販売されたGoogle Pixelスマートフォン（Pixel 3以降・34機種・551商品）について、
買取業者が公表している上限買取価格と、Yahoo!フリマの相場（販売価格）を毎日記録する
価格観測サイト。モトローラ観測所と同型の構成。

## 構成

- `scripts/collect.py` — マスター（ラクウル）＋フリマ相場の収集
- `scripts/collect_buy.py` — 買取8出典（携帯空間／ゲストモバイル／ドラゴンモバイル／
  リンクサス／買取楽園／買取ルデヤ／YTH／PRODIG）の収集
- `scripts/collect_specs.py` — スペック収集（Google公式＋Wikipedia）。
  日次では回さず、新機種追加時に手動実行する
- `scripts/generate_site.mjs` — サイト生成（`site-build/dist/` へ出力）
- `scripts/verify_site.mjs` — 生成後の検証（広告スロット・リンク・JS構文など）
- `scripts/deploy_ftp.py` — FTP差分同期デプロイ
- `scripts/db_io.py` — DBのSQLダンプ入出力（リポジトリには `data/kansoku.sql` を持つ）
- `scripts/make_icon.py` / `scripts/make_header.py` — アイコン・ヘッダーバナー生成
  （素材は `icon-candidates/icon-source-a.webp.b64`、Pixel Plushie灰色・社長選択A案）
- `assets/icon/*.b64` / `assets/header.webp.b64` — 生成器が dist へ配置する画像
- `data/kansoku.sql` — 価格DBのダンプ（Actionsが restore → 収集・生成 → dump して
  コミットし直す）
- `data/release_dates.json` — 発売日データ

収集器には出典単位の打ち切りガードを装備（出典がブロックされたら早期に打ち切り、
前回データで生成を続行する）。

## 日次更新

GitHub Actions `daily-update` が毎日06:30 JSTに
収集→生成→FTPデプロイ→IndexNow通知→DBコミットを実行する。
手動実行（workflow_dispatch）も可能。

必要なSecrets: `FTP_HOST` / `FTP_USER` / `FTP_PASSWORD`
（`ADSENSE_CODE` / `ADSENSE_SLOT_HTML` は任意。未登録でも生成器既定値の
手動スロットが入る）。

## ローカルでの生成・検証

```sh
python3 scripts/db_io.py restore   # kansoku.db が無い場合のみ
node scripts/generate_site.mjs
node scripts/verify_site.mjs
```

## 申し送り

- 容量不明89商品（コード形式の商品名）は名前照合系出典で価格が付かない
  （JAN直接照合系のみ付与）。必要になれば型番→容量の対応表を作る。
- 機種カードの商品画像はソフマップの外部URLを参照している（自前配信は未実施）。
- 経緯・状態は `STATUS.md` を参照。
