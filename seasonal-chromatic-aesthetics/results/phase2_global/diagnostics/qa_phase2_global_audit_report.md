# Phase 2 全球三文明闭环 · 质量审计与硬门禁报告（P2.1 法医修正版）

> `WB-P2-T04 + Cursor P2.1` | 100% 真实落盘数据驱动，零合成 / 零插值 / 零硬编码曲线。

## 1. 数据源与锁死基线合规

- `*_v1.csv` / `*_v2.csv`、`results/phase1_mvp/`、`results/phase1_r2/`：**零改动通过**。
- 西欧季节风景画（`WB-P2-T01` + `P2.1` 去重除噪）：原始 431 幅 $\to$ 剔除 3 幅军事行军误匹配（`on the march / march across`）、修正 1 幅春冰消融季节优先级、去重 12 幅 Met/Wikidata 跨库重复后，**净独立真实画作 `N = 416` 幅**；修复公历 1 月映射至小寒/大寒 `[23, 24]` 后实现 **12 公历月 `12/12`、4 季节 `4/4`、24 节气 `24/24` 全覆盖（零插值）**。
- 唐宋诗 `v3`（`WB-P2-T02`）：旧历四季 `spring=[1,2,3] summer=[4,5,6] autumn=[7,8,9] winter=[10,11,12] (R2.1 fixed)`；单月/单节气精锐层 `exact_bin_observational` 9594 联 / 86422 次色彩提及；`leaked_count = 0`，200 行抽样误击 `0/200`。

## 2. 三大文明核心统计发现（`P2.1` 历法与同源通道对齐后）

- **媒介信道带宽—时间导数滤波阶梯（本土生境 $M_2$ 平均 Akaike 权重）**：`{"Tang_YR": 0.9447980854830635, "Song_JN": 0.9743411756122471, "Tang_All": 0.957914910389131, "Song_All": 0.9941721859077906, "Song_Exact": 0.9953077200438658, "Heian_Kasane": 0.018676079527849897, "Western_Painting": 0.16461258464187534}`。
- **跨大陆生物地理特异性**：东亚古典诗词在本土季风区物候导数平均 $R^2 = 0.543$，跨配西欧海洋性温带坍缩至 $R^2 = 0.230$！
- **竺可桢春季物候南北推进物理凸组合 $\hat{\alpha}$**：岁时节令命题诗固守黄河祖源历法（$\hat{\alpha} = 0.00$），宋代江南实景诗显著顺应江南早春物候，江南—黄河冬季常绿留存差 `+0.0097`。

## 3. 五张正刊主图与硬门禁核验

| # | 正刊主图文件 | PNG 300 DPI | PDF 矢量 |
| :-- | :--- | :---: | :---: |
| 1 | `fig_main_01_mean_mire_and_chromatic_surprise.png` | OK | OK |
| 2 | `fig_main_02_media_hierarchy_and_model_competition.png` | OK | OK |
| 3 | `fig_main_03_cross_civilization_winter_compensation.png` | OK | OK |
| 4 | `fig_main_04_tang_song_ecological_plasticity_vs_imprint.png` | OK | OK |
| 5 | `fig_main_05_modern_solar_term_palette_genealogy.png` | OK | OK |

| 硬门禁项 | 结果 |
| :--- | :---: |
| N≥180 幅净独立真实西欧季节风景画 | `PASS` |
| 西欧风景画 12 公历月 / 4 季节 / 24 节气无断档 | `PASS` |
| 唐宋诗 v3 leaked_count = 0 且 200 行抽样零误击 | `PASS` |
| 旧历四季严格 [1..3]/[4..6]/[7..9]/[10..12] | `PASS` |
| 东亚诗歌本土物候 R² 显著高于西欧跨陆对照 | `PASS` |
| 五张正刊主图 PNG (300 DPI) + PDF 矢量齐备 | `PASS` |
| 100% 真实落盘数据 / 零合成零插值 | `PASS` |
| 全套 Phase 2 统计表齐备 | `PASS` |
