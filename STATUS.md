# Google Pixel買取＆販売価格観測所 STATUS

## 2026-12-10 出典調査（フェーズ0）完了

社長指示「Googleピクセル買取＆販売価格観測所作りなさい」を受け、モトローラ観測所の同型サイトとして
新設準備を開始。まず出典調査を実施した。成果物: research-sources.md（同フォルダ）。

### チェックポイント

- [x] 作業フォルダ ~/workspace/pixel-kansoku/ 作成
- [x] 機種マスター出典の確認: ラクウル（ソフマップ買取）カタログを採用見込み。
      キーワード横断で JAN 重複排除 577件（混入含む）、電話機の確定見込み 約450〜550商品。
      対象は日本発売 Pixel 3以降の34機種
- [x] 買取出典の実地確認: モトローラで使えた専門店群を優先的に実測
  - ◎ 実確認（Pixel掲載＋通常HTTP 200）: ゲストモバイル / 携帯空間 / ドラゴンモバイル /
    リンクサス買取 / 買取楽園 / 買取ルデヤ の6社
  - △ トゥインクルモバイル: Pixel取扱あり、カテゴリパス未特定（実装時に特定）
  - △ 追加候補: PRODIG（機種別・容量×状態の自動更新価格表）、スマホ買取のYTH（単独店・推移表あり）
  - × イオシス 403 / じゃんぱら サービス停止中（2026-11-25障害告知・再開未定）/
    ゲオ・モバステ 403（モトローラ時判定）/ ネットオフ 価格表なし
- [x] 販売出典の実地確認: Yahoo!フリマ ◎（モトローラと同一手法が動作）。
      Pixel 9 128GB 96件・中央値¥61,799 / 8a 93件・¥18,500 / 7a 128GB 98件・¥28,450 /
      10 Pro 256GB 93件・¥115,000。出品量はモトローラの約2倍で相場成立
- [x] スペック出典の確認: Google公式サポート技術仕様ページ ◎ 200 / GSMArena ◎ 200。
      Pixel は日本版≒グローバル版でバッテリー・重さは原則同一（米国mmWave版の重量差のみ注意）
- [x] 競合確認: **買取X (kaitorix.app) が強い直接競合**（Pixel 168点・約17〜20社の買取比較・
      推移グラフ・毎日更新）。モトローラのような無競合ではない。
      差別化軸は販売価格併記・中古買取・長期推移・スペックランキング

### 規模見込み

- 34機種 / 約450〜550商品（JAN単位）/ 約900〜1,150ページ（モトローラ264ページの約4倍）

### 次のステップ（未着手）

1. サイト名・サブドメイン・アイコンキャラクターの社長確認（モトローラの手順に倣う）
2. マスター構築（ラクウル収集。商品名パーサーはPixel表記向けに新規作成）
3. 買取6社の収集器（モトローラ collect_buy.py の流用＋Pixel照合）
4. フリマ収集（モトローラ collect.py 流用、Fold系はフル表記クエリ）
5. 生成器・日次ワークフロー・公開インフラ（モトローラと同一構成）

### 申し送り・注意

- イオシスは GitHub Actions 側IPで取得できるか未検証（モトローラの残課題と共通）
- Pixel 11シリーズの発売日、8 Pro 1TB等の国内販売有無はマスター構築時に確定させる
- 買取Xが競合にいるため、公開時は販売価格併記と中古買取を初期から入れること

---

## フェーズ1 チェックポイント（2026-12-10 13:2x JST）

- マスター構築完了：ラクウル取得636件（JAN重複排除後）→ 電話機551商品を採用。
  - 全34機種に商品あり。4a/4a(5G)/5a(5G) の表記揺れ同定を修正済み
    （「Pixel 4a 5G」表記・括弧なし5a→日本版は5a(5G)のみとして同定）。
  - キャリア内訳：SIMフリー197／ソフトバンク147／au105／ドコモ85／ワイモバイル17。
    コード形式商品名（GA109 ●K等）はラクウルのメーカー欄からキャリアを補完。
  - 容量不明89件（コード形式の商品名に容量表記なし。JAN直接照合の出典では価格付与可）。
  - 除外85件：watch35・no_model_match31（Pixel Stand等の周辺機器と推定）・
    buds14・tablet5。発売日は551件全件取得（data/release_dates.json）。
- 収集器：collect.py（マスター＋フリマ）／collect_buy.py（買取8出典）／
  collect_specs.py（公式→GSMArena補完）を実装。全出典に打ち切りガード装備。
- 残：買取収集→フリマ収集→スペック収集→異常監査→SQLダンプ→カバー率確定。

---

## フェーズ1 完了（2026-12-10）

### マスター
- ラクウル取得636件（JAN重複排除後）→ 電話機551商品を採用（全34機種に商品あり）。
- キャリア：SIMフリー197／ソフトバンク147／au105／ドコモ85／ワイモバイル17。
- 容量：128GB 198／256GB 170／512GB 51／64GB 41／1TB 2／不明89（コード形式商品名）。
- 除外85件：watch35・no_model_match31（周辺機器等）・buds14・tablet5。
- 発売日551件全件取得（data/release_dates.json）。

### 買取収集（8出典・全て取得成功、打ち切り発動なし）
| 出典 | 価格行 | 備考 |
|---|---|---|
| ゲストモバイル | 137 | JAN直接照合（未使用/中古） |
| 携帯空間 | 644 | 機種名+容量照合（未開封/中古） |
| リンクサス | 362 | 機種名+容量+版照合（新品/中古） |
| 買取楽園 | 163 | 機種名+容量照合（キャリア版同額） |
| ドラゴンモバイル | 370 | JAN優先照合（新品/中古） |
| 買取ルデヤ | 37 | JAN直接照合 |
| PRODIG（追加候補） | 29 | 記事内価格表（未使用S/美品A）。対象記事が少なく小規模 |
| YTH（追加候補） | 498 | 機種×容量ページ（未使用品/キズなし） |

### フリマ（Yahoo!フリマ）
- 機種×容量グループで集計。出品3,161件→527商品に相場付与（95.6%）。
- 空グループ6件（主に Pixel 3/4 の128GB等、タイトルに容量表記が無い出品が大半）。
- 価格なし11商品は全て Pixel 3/4 の旧機種（買取掲載も無し）。

### スペック
- 34機種×3項目（バッテリー/重さ/画面）全充足。
- Google公式サポート（6以降・重量は日本版相当側、バッテリーは標準値）を優先し、
  Wikipedia Infobox（wikitext API・機種ラベル単位抽出）で補完。
- GSMArena はこのVMのIPで Turnstile 検証に阻まれ使用不可だった。

### 異常監査（実施済み・誤対応は修正して再収集）
1. リンクサス「海外版」行（Pixel 5 で ¥1,100 等）が国内版JANに誤対応していた
   → 海外版を除外対象に追加し、ジャンク価格レンジの混入も遮断して再収集。
2. フリマのタイトル文字化け（\u デコード方式の不備）でアクセサリ除外が
   すり抜け、容量不明グループの中央値が ¥1,301 まで汚染されていた
   （Pixel 9 Pro 容量不明グループ）→ デコード修正＋除外語追加＋
   ¥3,000 未満の小物を本体集計から除外して再収集。修正後 ¥92,499〜。
3. 修正後の再監査：used>new 逆転 0件。買取最高値がフリマ中央値×1.2 を
   超える「逆転」は122商品あるが、最大でも1.52倍で、全て未使用品買取価格と
   中古中心のフリマ相場の比較による正当な逆転（誤対応なし）と判定。

### カバー率（確定）
- 価格付き商品 540/551 = 98.0%
- 買取カバー 467/551 = 84.8% / フリマカバー 527/551 = 95.6%
- スペック充足 34/34機種（全項目）

### 成果物
- data/kansoku.sql（ダンプ、復元検証済み: cards=551/prices=2,767/
  furima_stats=527/model_specs=34）＋ data/kansoku.db
- scripts/collect.py（マスター+フリマ）、scripts/collect_buy.py（買取8出典）、
  scripts/collect_specs.py、scripts/db_io.py（モトローラと同一方式）
- 全収集器に出典単位の打ち切りガード（Guard）を装備。

### フェーズ2への申し送り
- 容量不明89商品は名前照合系の出典で価格が付かない（JAN直接照合系のみ付与）。
  必要なら型番（GAコード）→容量の対応表を別途作る。
- フリマの空グループ6件は「容量表記なしタイトル」の取り込みが課題。
- イオシスは403のまま（Actions側IPでの再検証はモトローラと共通の残課題）。

## フェーズ2 開始（2026-12-10 21:32 JST）
- 社長指示「全部やれ」「順番どおりでいい」を受け、サイト生成器づくりを開始。
- モトローラ生成器（generate_site.mjs）を流用し、Pixel用に適応する。
  標準仕様（手動広告スロット既定値・ヘッダー非追従・下部固定ナビ・
  サイドバー内姉妹サイト/法務・PWA・IndexNow）を最初から入れる。
- 本番デプロイ・リポジトリ作成・サブドメイン・FTP・Secretsは行わない（アイコン確定後）。

### チェックポイント：生成器＋ステージング検証完了
- scripts/generate_site.mjs（モトローラ生成器を流用・Pixel適応、約1,530行）。
  機種同定は collect.py の model_key を移植、スペックは model_specs 表から取得、
  買取8出典（携帯空間/ゲストモバイル/ドラゴンモバイル/リンクサス/買取楽園/
  買取ルデヤ/YTH/PRODIG）。
- 標準仕様を組込済み：手動広告スロット既定値（ca-pub-9549524315892885 /
  9533069498 / auto＋全幅レスポンシブ / main冒頭 div.ad-slot、Secrets非依存）、
  ヘッダー非追従、下部固定ナビ、サイドバー（メニュー）内のみに姉妹サイト・
  法務・連絡先、PWAマニフェスト、IndexNowキー配信、検索（/search/）、
  ポートフォリオ（/mylist/、localStorage pixel-mylist、合計・外す→元に戻す・
  共有URL）、ランキング、2台比較、業者ページ。
- 在庫0仕様：フリマ出品0件は販売価格NULL扱い、表示は直近在庫あり価格＋記録日。
  未取得ラベルは出さず空欄。フリマ最安は中央値の35%未満（小物混入）を除外。
- ステージング生成：685ページ（34機種・551商品・容量グループ・業者8・固定等）、
  リンク切れ0。scripts/verify_site.mjs 全項目PASS（広告スロット全685ページ、
  position:sticky 0件、下部ナビ/マニフェスト/検索/ポートフォリオ全ページ、
  sitemap一致、インラインJS構文）。ローカルHTTPで主要9URL 200確認。
- 残：アイコンキャラ候補（社長選択）→ アイコン/ヘッダー組込 → 公開インフラ
  （リポジトリ・サブドメイン・FTP・Secrets・日次ワークフロー）。

### フェーズ2 完了（2026-12-10）
- 生成器・ステージング検証完了（685ページ、リンク切れ0、verify_site.mjs ALL PASS）。
  検証用 dist は片付け済み（再生成は node scripts/generate_site.mjs）。
- アイコン候補3案を icon-candidates/ に用意（README.md付き）：
  A=Pixel Plushie灰色 / B=同ミント / C=Bugdroid。公式デザイン確認済み。
- 残作業（アイコン確定後、社長と進める）：
  1. 選定案から favicon/icon-192/icon-512/maskable/apple-touch-icon 生成
     （assets/icon/*.b64）＋ヘッダーバナー作成（assets/header.webp.b64）
  2. GitHubリポジトリ作成・日次ワークフロー（収集→生成→FTPデプロイ、
     IndexNow通知含む）
  3. サブドメイン pixel.kurousagi-investor.com 追加・無料SSL・FTPアカウント・
     Secrets登録（FTP_HOST/FTP_USER/FTP_PASSWORD）
  4. 公開後：本番で広告タグ＋配信確認（公開完了条件）、Search Console
     サイトマップ送信・登録リクエスト、姉妹サイトへPixel追加
- 容量不明89商品の型番→容量対応表は未作成（名前照合系出典で価格が付かない
  問題は残るが、JAN直接照合系では付与済み。必要になれば作成）。

## フェーズ3 開始（2026-12-10 23:0x JST）
- 社長がアイコンA案（Pixel Plushie灰色）を選択。公開準備を実施する。
- やること：アイコン一式＋ヘッダーバナー生成（assets/icon/*.b64・
  assets/header.webp.b64）、姉妹サイトへPixel自身を追加、表はみ出し対策CSS
  （2026-12-10文字バグ点検の横展開）追加、再生成・検証、リポジトリ投入用
  ファイル一式（daily.yml 06:30 JST開始・README・deploy_ftp.py）用意。
- リポジトリ作成・サブドメイン・FTP・Secrets・デプロイは親がブラウザで実施。

### フェーズ3 完了（2026-12-10 23:0x JST、公開準備）
- アイコン一式を生成（scripts/make_icon.py、A案Pixel Plushie灰色・顔中心
  クロップ）: assets/icon/ に favicon.ico/png・icon-192・icon-512・
  icon-maskable-512・apple-touch-icon の .b64。48pxでもカメラバーと目が判別可。
- ヘッダーバナー生成（scripts/make_header.py、2240x1120、キャラ左＋
  「Google Pixel／買取＆販売価格観測所」右、青グラデーション）:
  assets/header.webp.b64。プレビューは icon-candidates/header-preview.png。
- 生成器の修正3件:
  1. `.hero` クラス衝突を解消（価格ボックスを `.hero-price` へ改名＋
     line-height明示）。ヘッダー組込でモトローラの文字重なりが再発する
     状態だったため、公開前に潰した。
  2. 表はみ出し対策CSSを追加（@media max-width:720px で table 横スクロール、
     2026-12-10文字バグ点検の横展開・他8サイトと同一）。
  3. 姉妹サイト一覧へ Pixel 自身を追加（8観測所＋Pixel＋本家＋ポイ活ラボ）。
- 再生成・検証: 685ページ、リンク切れ0、verify_site.mjs ALL PASS
  （広告スロット9533069498全ページ、position:sticky 0件）。
  アイコン・ヘッダー・マニフェスト組込を確認。スマホ幅390pxで
  トップ／機種（Pixel 10 Pro）／ランキングを実レンダリング目視し、
  文字重なり・表のはみ出しなし。検証用distは片付け済み。
- リポジトリ投入用一式を用意: .github/workflows/daily.yml（毎日06:30 JST
  開始＝cron 30 21 UTC、収集→生成→FTPデプロイ→IndexNow通知→DBコミット、
  workflow_dispatch付き）、README.md、scripts/deploy_ftp.py（モトローラから
  流用）。collect_specs.py は日次では回さない（model_specs全消去→再構築の
  ため、失敗時の欠落回避。新機種追加時に手動実行）。
- 収集ガード確認: collect.py／collect_buy.py は出典単位Guard装備。
  collect_specs.py はGuardなし（Google公式1件＋Wikipedia約34件・間隔あり。
  日次対象外のため許容）。
- 残（親がブラウザで実施）: リポジトリ作成・ファイル投入、サブドメイン
  pixel.kurousagi-investor.com 追加・無料SSL、FTPアカウント、
  Secrets（FTP_HOST/FTP_USER/FTP_PASSWORD）登録、daily-update初回実行、
  本番で広告タグ＋配信確認、Search Consoleサイトマップ送信・登録リクエスト、
  既存8観測所の姉妹サイトへPixel追加。
- 観察事項: 機種カードの商品画像はソフマップ外部URL参照（自前配信は未実施）。

### GitHub投入 試行記録（2026-12-10 23:07 JST）
- doujin-zukan/pixel-kansoku（空リポジトリ確認済み）へ22ファイルを
  GitHubコネクタ push_files で投入試行。認証情報混入チェック済み（検出なし）。
- 初期化で空README.mdの Initial commit（015b43e115ad61a946fa6a3c98911c000ea01eac）
  が作成されたが、tree作成が 403「Resource not accessible by integration」で失敗。
  22ファイルは未投入。原因見立て：新規リポジトリが Muse GitHub App の
  対象リポジトリ選択に入っていない（公開リポジトリのため読み取りは可能）。
- 次手：Appの対象に pixel-kansoku を追加するか、ブラウザのWebアップロードで投入。
  再投入時は既存README.md（空）を本リポジトリのREADME.mdで置き換える。

### GitHub投入 再試行記録（2026-12-10 23:1x JST）
- App「Meta Muse AI」の Repository access が「All repositories」であることを
  確認後、初期コミット（空README、015b43e）入りの状態で22ファイル一括
  push_files を再試行。結果は前回と同一エラーで失敗：
  「failed to create tree: POST .../git/trees: 403 Resource not accessible
  by integration」。リモートは無変更（main先端015b43e、空READMEのみ、
  部分投入なし）を確認済み。STATUS.md追記分の認証情報チェックも検出なし。
- 見立て：リポジトリ選択ではなく、App側の権限（Contents書き込み／
  git trees系API）不足の可能性が高い。push_files は常にtree作成を伴うため
  分割投入でも同エラーが見込まれ、再試行はしていない。
- 次手候補：①App権限の確認・付与後に再試行、②create_or_update_file
  （contents API、tree不要）で1ファイルずつ投入を試す、③ブラウザの
  Webアップロード。いずれも親・社長の判断待ち。

### GitHub投入 contents API経路（2026-12-10 23:1x〜23:2x JST）
- create_or_update_file（contents API）で1ファイルずつ投入し、15件成功：
  scripts/db_io.py、.github/workflows/daily.yml、README.md（空README置換）、
  assets/icon/apple-touch-icon.png.b64、favicon.ico.b64、icon-192.png.b64、
  data/release_dates.json、scripts/collect.py、collect_buy.py、
  collect_specs.py、deploy_ftp.py、generate_site.mjs、make_header.py、
  make_icon.py、verify_site.mjs。
- 128KB超の6件（assets/header.webp.b64、assets/icon/favicon.png.b64、
  icon-512.png.b64、icon-maskable-512.png.b64、data/kansoku.sql、
  icon-candidates/icon-source-a.webp.b64）は、--arguments-json の
  1引数上限（Linux MAX_ARG_STRLEN 128KB）で「Argument list too long」と
  なり contents API経路では投入不可だったため、この6件だけ push_files で
  投入し成功（commit 5f3b01cdcc26fe7b97ebde1208971b54ce00654d）。
  22件一括 push_files の tree 403 は、.github/workflows/daily.yml を
  含むtree作成が原因だった可能性が高い（contents APIでは同ファイル投入可）。
- 本STATUS.md投入をもって22件全件投入完了。data/kansoku.db は含めていない。
  認証情報混入チェックは全ファイル検出なし。

### GitHub投入 訂正（2026-12-10 23:2x JST）
- 上記記録の訂正：.github/workflows/daily.yml は投入できていなかった。
  create_or_update_file の応答は ok:true だが isError:true で、原文は
  「failed to create/update file: PUT .../contents/.github/workflows/daily.yml:
  403 Resource not accessible by integration」。読み戻しでも同ファイルは
  リモートに無く、該当コミットも無いことを確認した。Appに workflows
  権限が無いためと見られ、22件一括 push_files の tree 403 も同ファイルが
  原因だった可能性が高い。
- 実績：22件中21件投入済み（contents API 14件＋push_files 6件＋本STATUS.md）。
  残りは .github/workflows/daily.yml の1件のみ。投入にはブラウザの
  Webアップロードか、Appへの workflows 権限付与が必要。

### 初回公開確認（2026-12-11 00:45 JST）
- GitHub Actions daily-update 実行 #1（2026-12-10 23:21 JST手動開始、22分2秒）成功。
  全ステップ成功（Fetch prices／Build site／Check generated pages／Deploy via FTP 含む）。
  警告は Node.js 20 非推奨のみ。
- 本番 https://pixel.kurousagi-investor.com/ ：SSL警告なし。トップ／ランキング
  (/ranking/)／機種ページ (/pixel/pixel-10-pro/) 正常表示（2026-12-10価格）。
- 広告タグ ca-pub-9549524315892885／スロット9533069498 をレンダリング後HTMLで確認。
  ページ内スロットは unfilled で空白（3ページとも）。自動広告の全面広告（ビネット）は
  実際に表示。参考：/ads.txt は500 Internal Server Error（要確認）。
- スマホ幅（412px相当レンダリング＋狭幅表示）：トップ／ランキング／機種ページで
  文字重なり・表のはみ出しなし。
- Search Console（sc-domain:kurousagi-investor.com）：sitemap.xml を送信し
  「成功しました」・検出685ページ。トップページは未登録だったため
  インデックス登録をリクエストし受理（優先クロールキュー追加）。

### ads.txt 500エラー修正（2026-12-11 00:53確認分）
- 原因：Pixel生成器が ads.txt を出力していなかった（流用元モトローラも未出力。
  ラブカ・ホロカは生成器出力あり）。本番にファイルが無く500を返していた。
- 修正：scripts/generate_site.mjs の robots.txt 出力直後に ads.txt 出力を追加
  （内容はラブカ・ホロカと同一：google.com, pub-9549524315892885, DIRECT,
  f08c47fec0942fa0）。
- ローカル生成検証：685ページ、リンク切れ0、dist/ads.txt 出力と内容を確認。
  検証用distは片付け済み。
- 横展開メモ：モトローラも ads.txt 未出力の可能性が高い（要確認・同修正）。
  他サイト（アイカツ・ガンダム等）も生成器に ads.txt 出力が無いものがあるため、
  全観測所で本番 /ads.txt の有無を点検すること。

### ads.txt 修正の進捗・詰まり（2026-12-11 08:08 JST時点）
- 修正自体は完了済み（生成器へ2行追加、ローカル生成685ページ・リンク切れ0・
  dist/ads.txt 内容確認済み）。リモートとの差分が当該2行のみであることも確認済み。
- 詰まり：GitHubコネクタ経由のpush（push-files／create_or_update_file とも）が
  承認必須で、この実行文脈では承認カードを出せず policy_denied になる。
  リモート main 先端は 0d6114b（2026-12-10 daily update）のままで未投入。
  本番 https://pixel.kurousagi-investor.com/ads.txt は500のまま（2026-12-11朝確認）。
- 次手：承認が通る文脈（メイン側）で scripts/generate_site.mjs と STATUS.md を
  push → daily-update 手動実行 → 本番 /ads.txt 200確認。
- 全サイト ads.txt 一括確認（2026-12-11朝）：
  200＝ラブカ・ホロカ（内容も正しい）。
  500＝アイカツ・アイプリ・シャドバ・MTG・モトローラ・ガンダム・Pixel。
  403＝戸建て（kodate）。
  生成器が ads.txt を出すのはラブカ・ホロカのみで、他は全て同欠陥。
  全サイトへ同じ2行追加（robots.txt 出力直後）が必要。戸建ては生成器
  （build_prod.py）側への追加が要る。

### ads.txt 欠落修正（2026-12-11）
- 本番 /ads.txt が500（生成器が ads.txt を出力していなかった）。ラブカ・ホロカのみ生成器出力ありで200、他観測所は全て同じ欠陥だった。
- 修正：scripts/generate_site.mjs の robots.txt 出力直後に ads.txt 出力を追加（google.com, pub-9549524315892885, DIRECT, f08c47fec0942fa0）。
- 公開完了条件に ads.txt 200確認を含める（再発防止）。

- 2026-12-11：存在しないURLが404でなく500になる欠陥の横展開修正。404.html生成が無かったため生成を追加し、生成器に `writePage(".htaccess", "ErrorDocument 404 /404.html\n")` をads.txt出力直後へ追加（node --check OK）。本番反映はdaily-update実行後。

## 2026-12-11 広告枠3枠化
- 社長指示（PVを下回る表示回数のサイトは広告数を増やし本家並みに近づける）を受け、生成器のlayoutに中盤枠（本文のh2区切り・約45%地点）と下部枠（フッター直前）を追加。main冒頭枠と合わせて1ページ3枠。ユニットは既存9533069498を再利用、追従型は使わない。ホロカのカードページ下部枠9754032555は維持し重複させない。ラブカは表示回数が本家並み（約3.9回/ページ）のため対象外。

## 2026-12-11 verify欠陥横展開修正（デジモンdaily #2失敗の横展開）
- verify_site.mjs: ad-slot正規表現を /class="ad-slot[ "]/ へ（3枠化の ad-slot-top 等に一致）、sitemap判定をページ数-1（404除く）へ。generate_site.mjs: 中盤広告がcompareページのscript内h2へ挿入されJSを壊していたため、script範囲内のh2を除外。ローカル生成＋verify ALL PASS確認後 push 619e780。
- daily.yml の manifest git add 分離（存在時のみ追加）はローカル修正済みだが、コネクタにworkflows権限が無く未push（ブラウザ編集が必要）。リモートに data/deploy-manifest.json は存在するため現状のgit addは失敗しない。

## 2026-12-11 販売価格の出典追加（社長指示「販売が圧倒的に弱い」）
- 現状実測：販売出典はYahoo!フリマのみ（527/551商品）、買取は8社。販売が圧倒的に薄かった。
- 追加出典（scripts/collect_sale.py、collect.py all から自動実行、ワークフロー変更なし）：
  にこスマ（機種固定ページの在庫JSON、183商品）／楽天ラクマ（検索SSR、SOLD除外、235商品）／
  ヤフオク即決・固定価格のみ（401商品）。いずれも通常HTTP、403/429で出典打ち切り。
  Pixelでは新規3出典のいずれかで443/551商品に販売価格。
- 取得不可として明記：イオシス403、じゃんぱら停止中、ゲオ403、ソフマップ中古503、
  メルカリは静的HTMLに商品なし（内部APIはrobots禁止）、ハードオフはrobotsで検索禁止、
  ブックオフはスマホ本体取扱なし。価格.com機種ページはID対応表が前提のため次候補。
- 表示：機種・容量・JANページに「販売価格（出典別）」表（最安・中央値・件数・記録日・出典リンク）、
  トップの販売価格は全出典の最安＋出典名。sale_statsテーブル新設（db_ioのiterdumpに含まれる）。
- ローカル生成685ページ・リンク切れ0・verify ALL PASS。販売表は635ページに出力。

## 2026-12-12 CPU・モデム比較（社長指示）
- 性能ランキングに「CPU性能（Geekbench 6 マルチコア順）」表を追加。搭載SoC（日本国内モデル仕様の対応表 scripts/cpu_specs.mjs）・Geekbench 6シングル/マルチ（NanoReview SoC平均、2026-12-12取得、出典リンク明記）・モデム名・理論最大下り速度（SoCベンダー公表値）・買取最高値を表示。CPUランキング31機種（全34機種中、スコア出典なし3機種は表外）。
- 2台比較と機種ページのスペック表にもCPUスコア・モデムを追加。対応バンドはキャリアモデルで変わるため一覧は載せず、公式仕様確認の注記を付けた。推測値は入れず、出典の無い項目は空欄。
- ローカル生成＋検証（verify ALL PASS、モトローラは生成器のリンク/ヒーローガード異常0）確認後push。本番反映はdaily-update手動実行が必要。

## 2026-12-12 フリマ・値動きランキング削除（社長指示）
- ランキングページから「フリマ最安ランキング」と「値動きランキング（買取最高値・前日比）」の2セクションを削除。トップの案内文とランキングページのメタ説明も「逆転・性能・バッテリー容量など」に更新。逆転ランキング・性能ランキング（CPU・モデム比較）は維持。
- ローカル生成686ページ・リンク切れ0・verify ALL PASS、生成HTMLに削除対象見出し0件を実測。生成物は削除済み。本番反映はdaily-update手動実行が必要。

## 2026-12-13 機種画像の自前化（スマホ系3サイト）
- 本番トップ外部画像34件（image.sofmap.com）を実測。カード系方式に準拠し、collect.py selfhost_all（collect.py all から実行）と生成器の自前優先・検証済み外部URLフォールバックを実装。保存は assets/model-img/<JAN>.webp、WebP q88・解像度維持（巨大原画のみ長辺1200px上限）、Actions実行時に取得してその場でcommit/pushする設計（ワークフロー変更なし）。
- 複合キー同定：JAN＝機種名+型番+キャリア+色/容量。取得元URLのstemが自分のJAN、またはstemのJANの機種（model_key）が一致する場合のみ採用。別機種44件（例 Pixel 10 Pro Foldに11 Pro画像）＋同定不能6件の計50件は載せず未取得に倒した。同一画像の兄弟機種共用（Pro/XL等29件）は出典の正規仕様として保存。altは「機種名 画像」「機種名 型番 画像」。
- ローカル実測：377件自前化（合計約2.4MB、全件250x250）、生成686ページ・外部画像参照0・alt空欄0・画像リンク切れ0・verify ALL PASS。トップ34機種全て自前画像。
- 本番反映はdaily-update手動実行（dispatch）が必要。初回実行でActionsが377件取得・commitし、生成・FTPまで同runで反映される想定。

## 2026-12-13 型番パース失敗・収録漏れ横展開チェック（ラブカBP8 LLE欠落のPDCA）
- 実測: ラクウル現行636件→電話551件（34機種）＝DB551件、差分0件。除外85件の中身を全件確認: watch35・buds14・tablet5・no_model_match31（テレビチューナー/CD/フィギュア等）で電話の欠落なし。GA109 PIXEL11F) は商品名自体の表記で、card_code=GA109・機種同定は正常（連結異常なし）。
- 見つけた同型リスク: ①TARGET固定リストでPixel 11a/12以降がnon_target除外（合成テストで再現）②除外が理由別件数のみでJAN・商品名無記録 ③Google Pixelキーワード15ページ満杯打ち切り無警告 ④型番フォールバックがPIXEL7等24件を型番として誤抽出 ⑤ON CONFLICTがseries/card_code等を更新しない ⑥買取未照合・フリマ/販売除外が無記録 ⑦release_dates上書きで取得失敗時に発売日が消える。
- 修正: 11a追加＋将来世代（11以降の新バリアント・12以降）自動収録＋new_models警告、除外詳細（JAN・商品名）・parse_dropped・truncated_kwをrunsへ、検索キーワードにPixel 12/11a追加、PIXEL*トークンを型番にしない、ON CONFLICT全項目更新、発売日マージ保持、買取Matcher未照合記録、フリマ/販売除外集計。生成685ページ・34機種・551JAN・verify ALL PASS、site-build削除済み。
