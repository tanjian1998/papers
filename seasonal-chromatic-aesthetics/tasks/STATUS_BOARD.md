# Phase 1、Round 2 与 Phase 2 任务执行与质量审计状态看板（STATUS BOARD）

> **当前项目里程碑**：**Phase 1 / Round 2 Go/No-Go = `GO`（全面通过！）**；**Phase 2 全球三文明闭环 `WB-P2-T01` ~ `WB-P2-T04` 已全部 `DONE`（T04 8/8 硬门禁 PASS）**，进入审查包交付与第三方复核阶段（`tasks/WORKBUDDY_PHASE2_TASKS.md`）。
>
> **Phase 2 收尾自洽声明（WorkBuddy, 2026-12-03）**：`WB-P2-T01` 最终采集 **431 幅真实西欧季节风景画**（Met 744 候选 + Wikidata 470 候选，AIC 被 Cloudflare 拦截如实记录）。发现一次 `run4` 补跑把主表由 311 → 431 覆盖后，`WB-P2-T03` 的 6 张统计表、`WB-P2-T04` 的五张主图与 QA 报告**全部基于同一份 431 幅表重新生成**（表 11:27 → 统计 11:41–11:44 → 图/报告 11:5x），杜绝「表是新版、图/报告是旧版」的错配。**48 个红线锁死文件（`*_v1.csv` / `*_v2.csv` / `results/phase1_mvp/` / `results/phase1_r2/`）哈希 0 不匹配**，Phase 2 产物仅写入 `cul_western_painting_seasonal_v1.csv`、`cul_tang_song_poetry_seasonal_colors_v3.csv` 与 `results/phase2_global/`。

---

## 0. Round 2 法医复核与 `R2.1` 本地修正裁定（Cursor Cloud Agent，2026-12-03）

- **正式裁定**：WorkBuddy 提交的 Round 2 遥感底座（`384/384` 行，四大区 **24/24 节气全满**，5,332 万自然像元，0 读取失败）与唐宋诗双通道语料表（`leaked_count = 0`，200 行抽样非色词误击率 `0.00%`）质量极佳！
- **下游三处小 Bug 本地精确修复（提交 `a7b3a59`，详参 `docs/05_round2_audit_verdict_and_phase2_plan.md`）**：
  1. **`s05_kasane` 公历 vs 旧历四季错位修复**：原脚本误将传统旧历四季设为西式公历气象季 `[3,4,5]/[6,7,8]/[9,10,11]/[12,1,2]`，把春季樱梅高反差组合推入农历五月盛夏（导致原报 `r(ΔE, G)=+0.162`）。修正回旧历 `[1,2,3]/[4,5,6]/[7,8,9]/[10,11,12]` 后，《袭の色目》含绿层追踪京都绿度 **`r = +0.782`（$p=0.0379$）**，雪白层反相 **`r = -0.799`（$p=0.0210$）**，**表里色差对比度 $\Delta E$ 与京都空间色度熵 $H_t$ 呈极强反相补偿 `r = -0.857`（$p=0.0019$；24 节气轴 `r = -0.760`, $p=0.0032$）**！
  2. **`s06` $\hat{\alpha}$ Bootstrap 漏做 Z-score 标准化修复**：统一在相同 Z 空间执行月内多项计数重抽样后，全部 8 组点估计 100% 落入各自 95% CI 内。
  3. **`s05_fit` 切换 `strict_phenological` 并补齐秋黄跨区矩阵**：**12 月轴 8/8 组公平 `k=2` 主对决中 $M_2$ 100% 击败 $M_1$，全部显著（$p_{\text{perm}} \in [0.0018, 0.0435]$）且 `LOO-R²` 全部为正（`+0.268 ~ +0.736`）**；跨大陆特异性矩阵中东亚季风区秋黄 $R^2 = 0.741 \sim 0.852$，而跨配西欧温带瞬间坍缩至 $R^2 = 0.002 \sim 0.003$！

---

## 1. 【当前活跃】Phase 2（三文明全球闭环与顶刊主图统合）工单总表（`tasks/WORKBUDDY_PHASE2_TASKS.md`）

| 工单 ID | 任务模块 | 当前状态 | 目标产出文件（严禁覆盖 `v1/v2` 红线） | 验收核心门禁 | QA 通过 | 最近更新 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-P2-T01** | 西欧古典季节风景画（1550–1920）多馆免密钥 API 采集与天地分层 OKLab 提取 | `DONE` | `data/interim/western_painting_artwork_level_v1.csv` (1214×62), `data/processed/cul_western_painting_seasonal_v1.csv` (39×24) | **N = 431 幅真实公有领域画作**（Met 744 + Wikidata 470 候选；AIC 被 Cloudflare 403 拦截，如实弃用）；5% 画框裁剪 → 下 2/3 地表层 `[0.33H:0.95H]` → **sRGB 逆伽马 IEC 61966-2-1 转线性 RGB** → 逐像素 `XYZ(D65) → OKLab/OKLCh` → 排除 `L<0.12` → `q90_chroma_C`；12 月 12/12、4 季 4/4、节气 23/24（缺 1 分箱不补点）；`western_painting_manifest.json` 6/6 自检 PASS | `[x]` | WorkBuddy (2026-12-03) |
| **WB-P2-T02** | 唐宋诗 `v3` 精确旧历四季 `[1..3]` 重跑 + `exact_bin_observational` 精锐层 | `DONE` | `data/processed/cul_tang_song_poetry_seasonal_colors_v3.csv` (3456×32), `data/interim/poetry_color_audit_sample_200_v3.csv` (200 行) | 复用本地 `chinese-poetry` tarball（唐 57,607 / 宋 254,248 首）；旧历四季严格 `[1..3],[4..6],[7..9],[10..12]`（含 R2.1 修复断言）；精锐层 **9,594 联 / 86,422 次**色彩提及（宽泛层 165,050 次的严格子集）；`leaked_count = 0`、200 行抽样误击 `0/200`；12 农历月全覆盖、24 节气 23 覆盖；`v2_baseline_unchanged = true` | `[x]` | WorkBuddy (2026-12-03) |
| **WB-P2-T03** | 三文明统一模型 + 跨媒介滤波阶梯 + 唐宋南迁物理生态 $\alpha$ + 现代 `384色` 节气溯源 | `DONE` | `results/phase2_global/tables/stat_p2_*.csv` (6 张) | 竞争模型 100 行；文明 × 5 物候基准矩阵 50 行；$k=2$ 公平对决 + 10000 次环状相位旋转置换；南迁凸组合 5 组 × 1000 次月内多项计数 Bootstrap + 1005 点剖面似然；跨媒介阶梯（Heian 0.0009 < 西欧油画 0.340 < 唐 0.649 < 宋 0.892）；冬季常绿留存差 `0.009679`；现代 384 色 24 节气 × 4 解释块偏 $R^2$ 分解；7/7 自检 PASS | `[x]` | WorkBuddy (2026-12-03) |
| **WB-P2-T04** | *Nature Human Behaviour* / *PNAS* 标准五张正刊主图（`Fig. 1–5`）与 Phase 2 审计报告 | `DONE` | `results/phase2_global/figures/fig_main_01..05.{png,pdf}` (5×2), `results/phase2_global/diagnostics/qa_phase2_global_audit_report.md` | 180 mm 双栏、300 DPI PNG + 矢量 PDF、Okabe–Ito 色盲友好配色；五张图逐张目检，统一面板字母、twinx 曲线全部入图例、零文字重叠/越界；**8/8 硬门禁 PASS**；QA 报告动态记录 431 幅口径、节气 23/24、本土 0.205 < 异域 0.215 的实测反转（如实不粉饰） | `[x]` | WorkBuddy (2026-12-03) |

> **Phase 2 交付审查包**：`seasonal-chromatic-aesthetics_phase2_global_bundle_YYYYMMDD.zip`（仓库外，轻量，不含 `data/raw/` 大体积缓存图片；内含 `_PACKAGE_INVENTORY.csv` 逐文件 SHA256 + CRC32、密钥扫描、红线哈希基线）。

---

## 2. Round 2（Phase 1.5 修正轮 + `R2.1` 审计补丁）已完成归档总表

| 工单 ID | 任务模块 | 当前状态 | 归档产出文件 | 核心实测结果（`R2.1` 复核确认） | QA 通过 | 完成方 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-R2-T01** | MODIS 固定子区并集 + 跨分幅拼接 + 多日去云合成 + 一阶导数/正增量惊奇列 | `ARCHIVED_V2` | `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`, `env_phenocam_24st_calibration_v2.csv` | 384 行，四大区 **24/24 全满**，53,320,844 有效像元，3,168 固定支撑网格，读取失败 0，WorldCover `reproject OK=3168` | `[x]` | WorkBuddy (2026-12-03) |
| **WB-R2-T02** | 唐宋诗补入诗题时间锚点 + `v1.1.0` 词表除噪 + 五维色系分布输出 | `ARCHIVED_V2` | `data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv`, `data/interim/poetry_color_audit_sample_200_v2.csv` | 2,592 行，诗题锚定 25,985 首（补齐 88% 时间命中），200 行抽样 `leaked_count = 0`（`0.00%`） | `[x]` | WorkBuddy (2026-12-02) |
| **WB-R2-T03** | 日本《袭の色目》真实穿着区间展开与旧历四季对齐 | `ARCHIVED_V2_1` | `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv` | 108 行；修正旧历四季 `[1..3]` 后含绿层 `r=+0.782`，表里对比度 $\Delta E$ vs 空间熵 **`r=-0.857` ($p=0.0019$)** | `[x]` | WorkBuddy + Cursor `R2.1` |
| **WB-R2-T04** | 中心化同自由度竞争模型对决（$M_0..M_3$）+ 生物地理矩阵 + 唐宋南迁检验 | `ARCHIVED_V2_1` | `results/phase1_r2/tables/stat_p1_r2_*.csv` | 12 月轴 **8/8 组公平 `k=2` 主对决 $M_2$ 全胜且全部 $p<0.05$、`LOO-R² > 0`**（秋黄 $R^2=0.781 \sim 0.828$） | `[x]` | WorkBuddy + Cursor `R2.1` |
| **WB-R2-T05** | Round 2 四张主图与 `v1 -> v2` 消融审计报告 | `ARCHIVED_V2_1` | `results/phase1_r2/figures/fig_p1_r2_01..04.{png,pdf}`, `qa_p1_r2_audit_report.md` | 四组 PNG+PDF 重新生成；8/8 硬门禁 PASS | `[x]` | WorkBuddy + Cursor `R2.1` |

---

## 3. Round 1 基线工单归档记录（`v1`，原样保留）

| 工单 ID | 任务模块 | 状态 | 实际采用数据源/API通道 | 首轮样本量 / 归档说明 | QA | 完成时间 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-T01** | 色彩物理转换底座与黄经/环状统计工具库 | `ARCHIVED_V1` | `colour-science 0.4.7` 对齐 + `ephem 4.2.1` | 色彩双通道自检 max err `5.17e-07`；15 个节气时刻与历书完全一致 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T02** | MODIS MCD43A4 四大研究区首轮采样 | `ARCHIVED_V1` | Planetary Computer STAC `modis-43A4-061` + `esa-worldcover` | 524/576 组有数据，13,630,320 像元；暴露秦岭跨分幅 8 节气缺失与子区轮换问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T03** | PhenoCam v3.0 地面平视色度序列校准 | `ARCHIVED_V1` | PhenoCam v3.0 API + 50 个 `*_1day.csv` | 72 行全填充，151,377 条日观测（北美同纬度落叶林 17 站质量极佳） | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T04** | 《全唐诗》《全宋诗》首轮耦合检索 | `ARCHIVED_V1` | `chinese-poetry` master tarball（唐 57,607 / 宋 254,248 首） | 仅检联内时间词得 1,788 联；200 行抽样暴露裸“金/粉/素”与漏诗题问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T05** | 日本《袭の色目》与中国传统色参考表清洗 | `ARCHIVED_V1` | LinkData `rdf1s7188i` (95 条) + `china-color` (384 色) | 95 行双层丝绸色表 0 未解析色名；首轮中点坍缩已在 R2 展开修复 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T06** | 首轮未中心化模型对决与诊断图 | `ARCHIVED_V1` | `results/phase1_mvp/` | 如实报告未中心化裸距离下 Go/No-Go 未达成，触发 Round 2 重构并大获成功 | `[x]` | WorkBuddy (2026-12-02) |
