// CPU・モデム比較データ（2026-12-12 社長指示で追加）
// 搭載SoCは日本国内モデルの公表仕様に基づく対応表。裏取りできない機種は入れない（空欄）。
// Geekbench 6 スコアは NanoReview「Smartphone Processors Ranking」のSoC平均値
// （シングル/マルチ、2026-12-12取得 https://nanoreview.net/en/soc-list/rating ）。
// 機種・冷却・ファームウェアで実測は前後する。出典に無いSoCはスコア空欄。
// モデム名・理論最大下り速度はSoCベンダーの公表仕様。対応バンド・実速度は
// キャリアモデルと回線条件で変わるため、バンド一覧は載せない。
export const CPU_SPECS = {
 "pixel-11-pro-fold": {
  "chip": "Google Tensor G6",
  "gbSingle": 2755,
  "gbMulti": 7563,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-11-pro-xl": {
  "chip": "Google Tensor G6",
  "gbSingle": 2755,
  "gbMulti": 7563,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-11-pro": {
  "chip": "Google Tensor G6",
  "gbSingle": 2755,
  "gbMulti": 7563,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-11": {
  "chip": "Google Tensor G6",
  "gbSingle": 2755,
  "gbMulti": 7563,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-10-pro-fold": {
  "chip": "Google Tensor G5",
  "gbSingle": 2305,
  "gbMulti": 6054,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-10-pro-xl": {
  "chip": "Google Tensor G5",
  "gbSingle": 2305,
  "gbMulti": 6054,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-10-pro": {
  "chip": "Google Tensor G5",
  "gbSingle": 2305,
  "gbMulti": 6054,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-10": {
  "chip": "Google Tensor G5",
  "gbSingle": 2305,
  "gbMulti": 6054,
  "modem": "5Gモデム",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-10a": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-9a": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-9-pro-fold": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-9-pro-xl": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-9-pro": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-9": {
  "chip": "Google Tensor G4",
  "gbSingle": 1707,
  "gbMulti": 4431,
  "modem": "Exynos 5400 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-8a": {
  "chip": "Google Tensor G3",
  "gbSingle": 1722,
  "gbMulti": 4458,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-8-pro": {
  "chip": "Google Tensor G3",
  "gbSingle": 1722,
  "gbMulti": 4458,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-8": {
  "chip": "Google Tensor G3",
  "gbSingle": 1722,
  "gbMulti": 4458,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-fold": {
  "chip": "Google Tensor G2",
  "gbSingle": 1461,
  "gbMulti": 3867,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-7a": {
  "chip": "Google Tensor G2",
  "gbSingle": 1461,
  "gbMulti": 3867,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-7": {
  "chip": "Google Tensor G2",
  "gbSingle": 1461,
  "gbMulti": 3867,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-7-pro": {
  "chip": "Google Tensor G2",
  "gbSingle": 1461,
  "gbMulti": 3867,
  "modem": "Exynos 5300 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-6a": {
  "chip": "Google Tensor",
  "gbSingle": 1477,
  "gbMulti": 3595,
  "modem": "Exynos 5123 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-6-pro": {
  "chip": "Google Tensor",
  "gbSingle": 1477,
  "gbMulti": 3595,
  "modem": "Exynos 5123 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-6": {
  "chip": "Google Tensor",
  "gbSingle": 1477,
  "gbMulti": 3595,
  "modem": "Exynos 5123 5G",
  "fiveG": true,
  "downGbps": null
 },
 "pixel-5a-5g": {
  "chip": "Snapdragon 765G",
  "gbSingle": 799,
  "gbMulti": 1836,
  "modem": "Snapdragon X52 5G",
  "fiveG": true,
  "downGbps": 3.7
 },
 "pixel-5": {
  "chip": "Snapdragon 765G",
  "gbSingle": 799,
  "gbMulti": 1836,
  "modem": "Snapdragon X52 5G",
  "fiveG": true,
  "downGbps": 3.7
 },
 "pixel-4a-5g": {
  "chip": "Snapdragon 765G",
  "gbSingle": 799,
  "gbMulti": 1836,
  "modem": "Snapdragon X52 5G",
  "fiveG": true,
  "downGbps": 3.7
 },
 "pixel-4a": {
  "chip": "Snapdragon 730G",
  "gbSingle": null,
  "gbMulti": null,
  "modem": "LTE",
  "fiveG": false,
  "downGbps": null
 },
 "pixel-4-xl": {
  "chip": "Snapdragon 855",
  "gbSingle": 968,
  "gbMulti": 2731,
  "modem": "LTE（5Gは外付けモデム機のみ）",
  "fiveG": false,
  "downGbps": null
 },
 "pixel-4": {
  "chip": "Snapdragon 855",
  "gbSingle": 968,
  "gbMulti": 2731,
  "modem": "LTE（5Gは外付けモデム機のみ）",
  "fiveG": false,
  "downGbps": null
 },
 "pixel-3a-xl": {
  "chip": "Snapdragon 670",
  "gbSingle": null,
  "gbMulti": null,
  "modem": "LTE",
  "fiveG": false,
  "downGbps": null
 },
 "pixel-3a": {
  "chip": "Snapdragon 670",
  "gbSingle": null,
  "gbMulti": null,
  "modem": "LTE",
  "fiveG": false,
  "downGbps": null
 },
 "pixel-3-xl": {
  "chip": "Snapdragon 845",
  "gbSingle": 566,
  "gbMulti": 2130,
  "modem": "Snapdragon X20 LTE",
  "fiveG": false,
  "downGbps": 1.2
 },
 "pixel-3": {
  "chip": "Snapdragon 845",
  "gbSingle": 566,
  "gbMulti": 2130,
  "modem": "Snapdragon X20 LTE",
  "fiveG": false,
  "downGbps": 1.2
 }
};
