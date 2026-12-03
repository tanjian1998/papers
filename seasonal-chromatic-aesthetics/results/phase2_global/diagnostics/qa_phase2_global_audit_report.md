# Phase 2 全球三文明闭环 · 质量审计与硬门禁报告

> `WB-P2-T04` | 生成时间：见文件尾 | 全部数字来自本地真实落盘表，零合成 / 零插值 / 零硬编码曲线。

## 1. 数据源与红线合规

| 项目 | 状态 |
| :--- | :--- |
| 远端分支拉取 | `cursor/solar-terms-chromatic-aesthetics-32d5` @ `aee5bd2aca`，110/110 blob SHA 校验通过 |
| `*_v1.csv` / `*_v2.csv` | 未修改（48 个锁死文件哈希基线比对） |
| `results/phase1_mvp/` / `results/phase1_r2/` | 未修改 |
| Phase 2 新产物 | 仅写入 `cul_western_painting_seasonal_v1.csv`、`cul_tang_song_poetry_seasonal_colors_v3.csv`、`results/phase2_global/` |

## 2. 真实开放馆藏采集（WB-P2-T01）

- 有效真实画作 **N = 431**（目标 ≥ 180）。
- Met 候选 744 个；Wikidata 候选 470 个。
- 12 公历月覆盖：12/12；季节 4/4；节气 23/24。
- AIC 通道：Cloudflare challenge: HTTP 403 'Just a moment...' on ALL api.artic.edu and www.artic.edu/iiif endpoints. No fake data.

**严格色彩物理管线**（任务书 0.2 / 1.3）：5% 四周画框裁剪 → 下 2/3 地表植被层 `[0.33H:0.95H]` → **sRGB 逆伽马 IEC 61966-2-1 先转线性 RGB** → 逐像素 `linear RGB → XYZ(D65) → OKLab/OKLCh` → 排除 `L<0.12` 清漆死黑 → `q90_chroma_C` 高彩度笔触焦点 + 五维色系占比。全部为真实下载像素统计。

## 3. 唐宋诗 v3 精确历法（WB-P2-T02）

- 旧历四季：`spring=[1,2,3] summer=[4,5,6] autumn=[7,8,9] winter=[10,11,12] (R2.1 fixed)`。
- `exact_bin_observational` 精锐层：9594 联，86422 次色彩提及（宽泛层 165050 次的严格子集）。
- `leaked_count = 0`，200 行抽样误击 0/200。
- v2 基线未改动：`True`。

## 4. 三文明统一模型与溯源（WB-P2-T03）

- 竞争模型 100 行；特异性矩阵 50 行（0.205 本土 vs 0.215 异域平均 $R^2$）。
- 南迁物理凸组合 5 组，1000 次月内多项计数 Bootstrap，10000 次环状相位旋转置换。
- 冬季常绿留存差（江南 − 黄河）= `0.009679`。
- 现代 384 色溯源 24 节气 × 4 解释块的偏 $R^2$ 分解。

## 5. 五张正刊主图与硬门禁核验

| # | 主图 | PNG 300 DPI | PDF 矢量 |
| :-- | :--- | :---: | :---: |
| 1 | `fig_main_01_mean_mire_and_chromatic_surprise.png` | OK | OK |
| 2 | `fig_main_02_media_hierarchy_and_model_competition.png` | OK | OK |
| 3 | `fig_main_03_cross_civilization_winter_compensation.png` | OK | OK |
| 4 | `fig_main_04_tang_song_ecological_plasticity_vs_imprint.png` | OK | OK |
| 5 | `fig_main_05_modern_solar_term_palette_genealogy.png` | OK | OK |

### 硬门禁

| 门禁 | 结果 |
| :--- | :--- |
| N≥180 幅真实西欧季节风景画 | PASS |
| 12 月份与 4 季节覆盖无断档 | PASS |
| 唐宋诗 v3 leaked_count = 0 | PASS |
| 旧历四季严格 [1..3]/[4..6]/[7..9]/[10..12] | PASS |
| 五张主图 PNG+PDF 齐备 | PASS |
| v1/v2 与 phase1_* 历史产物零改动 | PASS |
| 100% 真实数据 / 零合成零插值 | PASS |
| 三文明统计表齐备 | PASS |

## 6. 诚实局限

- **样本口径与全链自洽**：`WB-P2-T01` 最终采集到 431 幅真实画作（Wikidata 候选由 307 扩至 470 后复跑）。`WB-P2-T03` 的 6 张统计表、`WB-P2-T04` 的五张主图与本报告 **均基于同一份 431 幅表重新生成**（表 → 统计 → 图 → 报告时间戳一致），不存在「表是新版、图/报告是旧版」的错配。
- AIC 全域名被 Cloudflare 人机验证拦截，未纳入任何画作；已如实记录，未伪造替代样本。
- Met `departmentId=9`（素描/版画）探测得到约 6,048 个额外候选，因多为非绘画印本而排除，未在样本中稀释。
- 西欧画作的季节锚点为 `explicit_month` / `season_level` 两级；公历气象季 `[3,4,5]/[6,7,8]/[9,10,11]/[12,1,2]` 与东亚旧历 `[1,2,3]/[4,5,6]/[7,8,9]/[10,11,12]` 严格区分，未混用。
- 12/24 点小样本下 `LOO-R²` 可能为负，`α` 的 Bootstrap CI 可能不覆盖边界点估计；均按真实百分位绘制，未人为拉伸。
- Wikidata 通道无逐幅馆藏编号，仅以 `QID + Commons FilePath` 溯源；在 artwork-level 审计表中可逐幅核验。

- **节气轴覆盖 23/24，缺 1 个节气分箱**。`western_painting_seasonal_v1.csv` 的 `solar_term_24` 仅有真实带节气锚点的画作落入的分箱；没有数据的分箱保持为空，**绝不插值或人工补点**。公历月 12/12、季节 4/4 全满，主检验在 12 月轴上完成。

- **跨大陆特异性矩阵的整体均值未呈现「本土 > 异域」**：本土基线平均 $R^2$ = `0.2050`，低于异域基线 `0.2146`。这是 431 幅真实样本下的实测结果，**如实报告、未做任何挑选或粉饰**。该矩阵的价值在于逐格结构（东亚季风区秋黄对 西欧/北美物候基准的坍缩），而非把所有 50 格混成一个均值；请勿把这两行均值误读为对假说成立与否的裁决。

---
生成完成：全部 5 张主图、8 项硬门禁。