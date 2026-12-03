# Phase 1、Round 2 与 Phase 2 任务执行与质量审计状态看板（STATUS BOARD）

> **当前项目里程碑**：
> - **Phase 1 / Round 2 Go/No-Go = `GO`（全面通过！）**
> - **Phase 2 全球三文明闭环（`WB-P2-T01` ~ `WB-P2-T04` + Cursor `P2.1` 法医修正）= `GO`（8/8 硬门禁全面 PASS！）**
> - **当前阶段**：**顶刊手稿定稿与投稿冲刺阶段**（首版完整英文手稿 [`manuscript/MANUSCRIPT_DRAFT_v1.md`](../manuscript/MANUSCRIPT_DRAFT_v1.md) 与 Phase 2 终审裁定书 [`docs/06_phase2_audit_verdict_and_manuscript_synthesis.md`](../docs/06_phase2_audit_verdict_and_manuscript_synthesis.md) 已落盘）。

---

## 0. Phase 2 法医复核、`P2.1` 精确修复与终审裁定（Cursor Cloud Agent，2026-12-03）

- **WorkBuddy Phase 2 原始交付归档（提交 `8b9e5a6`）**：48 个红线锁死文件（`*_v1.csv` / `*_v2.csv` / `results/phase1_mvp/` / `results/phase1_r2/`）SHA-256 哈希 0 不匹配；成功采集西欧公有领域季节风景画（Met + Wikidata，线性光 `IEC 61966-2-1` -> `OKLab` 天地分层）并完成唐宋诗 `v3` 重跑（新增零展宽单分箱精锐层 `exact_bin_observational` 9,594 联 / 86,422 次色彩提及，200 行抽样误击 `0/200`）。
- **`P2.1` 本地法医级修正（提交 `96771a3`，详参 `docs/06_phase2_audit_verdict_and_manuscript_synthesis.md`）**：
  1. **西欧风景画样本除噪去重与 1 月节气映射修复（`s00_clean_reaggregate_western_paintings.py`）**：剔除 3 幅军事行军误击（`on the march / march across`）、恢复 1 幅春冰消融画作春季归属、去重 12 幅跨库同画重复，得到 **净独立真实画作 `N = 416` 幅**；将公历 1 月修正映射至 `[23 (小寒), 24 (大寒)]`，实现 **12 公历月 `12/12`、4 季节 `4/4`、24 节气 `24/24` 零插值全覆盖**！
  2. **公历/农历轴配对与同源预测元修复（`s01`）**：修复西欧油画 `gregorian_month_12` 与 MODIS 天文公历月精确对齐及春绿/秋黄/冬雪同源物理预测元配对，一举揭开 **跨媒介信道带宽—导数滤波阶梯**：东亚诗词本土 $M_2$ 平均 Akaike 权重 **`0.945 ~ 0.995`（10/10 全胜）** vs 西欧油画 **`0.165`（$M_1$ 表面状态占 `0.835`）** vs 平安染织生长季含绿层 **`0.019`（$M_1$ 冠层包络占 `0.981`）**；东亚诗词秋黄通道在本土 $R^2=0.584 \sim 0.816$，跨配西欧温带坍缩至 **`0.004 ~ 0.061`**！
  3. **唐 $\to$ 宋南迁全年三通道联合尺度物理 $\hat{\alpha}$ 修复（`s01` & `Fig. 4b`）**：分离出 **宋代岁时命题诗 $\hat{\alpha}=0.000$（固守黄河历法）**、**唐代实景诗 $\hat{\alpha}=0.065$** vs **宋代江南实景诗 $\hat{\alpha}=0.605 \sim 0.710$（强烈顺应江南生态）**！
  4. **正刊主图 `Fig. 1b/1c` 双轴对齐与 `Fig. 5a` 真实 `OKLab -> sRGB` 感知色轮重绘（`s02`）**：五张 300 DPI PNG + 矢量 PDF 主图逐张目检零瑕疵，**8/8 硬门禁全面 PASS**！

---

## 1. Phase 2（三文明全球闭环与顶刊主图统合）已完成工单总表

| 工单 ID | 任务模块 | 当前状态 | 归档产出文件 | 终审实测核心指标（`P2.1` 复核定稿） | QA 通过 | 完成方 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-P2-T01** | 西欧古典季节风景画（1550–1920）多馆免密钥 API 采集与天地分层 OKLab 提取 | `ARCHIVED_P2_1` | `data/interim/western_painting_artwork_level_v1.csv`, `data/processed/cul_western_painting_seasonal_v1.csv` (40×24) | **净独立真实画作 `N = 416` 幅**（Met + Wikidata 公有领域，除噪去重后）；线性光 `IEC 61966-2-1` → `OKLab`；**12 公历月 `12/12`、4 季 `4/4`、24 节气 `24/24` 全覆盖（零插值）**；冬季地表色度熵降 `53%` 而画内对比度 $\Delta E_{90-10} \approx 0.41$ 稳态维持 | `[x]` | WorkBuddy + Cursor `P2.1` |
| **WB-P2-T02** | 唐宋诗 `v3` 精确旧历四季 `[1..3]` 重跑 + `exact_bin_observational` 精锐层 | `ARCHIVED_P2` | `data/processed/cul_tang_song_poetry_seasonal_colors_v3.csv` (3456×32), `data/interim/poetry_color_audit_sample_200_v3.csv` | 全量唐 57,607 / 宋 254,248 首；旧历四季严格 `[1..3],[4..6],[7..9],[10..12]`；单月/单节气精锐层 **9,594 联 / 86,422 次**色彩提及；`leaked_count = 0`（`0/200` 误击） | `[x]` | WorkBuddy (2026-12-03) |
| **WB-P2-T03** | 三文明统一模型 + 跨媒介滤波阶梯 + 唐宋南迁物理生态 $\alpha$ + 现代 `384色` 节气溯源 | `ARCHIVED_P2_1` | `results/phase2_global/tables/stat_p2_*.csv` (6 张) | 竞争模型 140 行 + 特异性矩阵 70 行；本土 $M_2$ 权重阶梯：诗词 `0.945~0.995` >> 西欧油画 `0.165` > 平安含绿层 `0.019`；南迁物理 $\hat{\alpha}$：岁时命题 `0.000` < 唐实景 `0.065` << 宋江南 `0.605~0.710`；现代 384 色：诗词先验 $R^2=0.351$ ($p=0.0099$)，$M_1$ 偏 $R^2 < 0.05$ | `[x]` | WorkBuddy + Cursor `P2.1` |
| **WB-P2-T04** | *Nature Human Behaviour* / *PNAS* 标准五张正刊主图（`Fig. 1–5`）与 Phase 2 审计报告 | `ARCHIVED_P2_1` | `results/phase2_global/figures/fig_main_01..05.{png,pdf}`, `results/phase2_global/diagnostics/qa_phase2_global_audit_report.md` | 180 mm 双栏、300 DPI PNG + 矢量 PDF、真实 `OKLab->sRGB` 色轮还原、双轴精确锁相；**8/8 硬门禁 PASS** | `[x]` | WorkBuddy + Cursor `P2.1` |
| **MS-V1** | *Nature Human Behaviour* / *PNAS* 英文顶刊首版完整手稿撰写 | `DONE` | `manuscript/MANUSCRIPT_DRAFT_v1.md`, `docs/06_phase2_audit_verdict_and_manuscript_synthesis.md` | 摘要 + 引言 + 五节实证结果（逐一锚定 `Fig. 1–5` 与 `Table 1–2` 真实落盘统计量）+ 讨论 + 方法学 + 数据代码可用性声明 + 图注齐备 | `[x]` | Cursor Cloud Agent (2026-12-03) |

---

## 2. Round 2（Phase 1.5 修正轮 + `R2.1` 审计补丁）已完成归档总表

| 工单 ID | 任务模块 | 当前状态 | 归档产出文件 | 核心实测结果（`R2.1` 复核确认） | QA 通过 | 完成方 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **WB-R2-T01** | MODIS 固定子区并集 + 跨分幅拼接 + 多日去云合成 + 一阶导数/正增量惊奇列 | `ARCHIVED_V2` | `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`, `env_phenocam_24st_calibration_v2.csv` | 384 行，四大区 **24/24 全满**，53,320,844 有效像元，3,168 固定支撑网格，读取失败 0，WorldCover `reproject OK=3168` | `[x]` | WorkBuddy (2026-12-03) |
| **WB-R2-T02** | 唐宋诗补入诗题时间锚点 + `v1.1.0` 词表除噪 + 五维色系分布输出 | `ARCHIVED_V2` | `data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv`, `data/interim/poetry_color_audit_sample_200_v2.csv` | 2,592 行，诗题锚定 25,985 首（补齐 88% 时间命中），200 行抽样 `leaked_count = 0`（`0.00%`） | `[x]` | WorkBuddy (2026-12-02) |
| **WB-R2-T03** | 日本《袭の色目》真实穿着区间展开与旧历四季对齐 | `ARCHIVED_V2_1` | `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv` | 108 行；修正旧历四季 `[1..3]` 后含绿层 `r=+0.782`，表里对比度 $\Delta E$ vs 空间熵 **`r=-0.857` ($p=0.0019$)** | `[x]` | WorkBuddy + Cursor `R2.1` |
| **WB-R2-T04** | 中心化同自由度竞争模型对决（$M_0..M_3$）+ 生物地理矩阵 + 唐宋南迁检验 | `ARCHIVED_V2_1` | `results/phase1_r2/tables/stat_p1_r2_*.csv`, `results/phase2_global/tables/stat_ext_00_round2_codex_recalibration.csv` | 12 月轴 **8/8 组公平 `k=2` 主对决 $M_2$ 在 $R^2_w$、AIC 与 `LOO-R² > 0` 上全胜**（秋黄 $R^2_w=0.781 \sim 0.828$；纯 12 月平移 6/8 排第 `1/12`，$p_{\text{shift}}=1/12\approx 0.083$；成对加权差 $P_{\text{HAC}}<0.05$ 达 6/8 组） | `[x]` | WorkBuddy + Cursor `R2.1/P2.2` |
| **WB-R2-T05** | Round 2 四张主图与 `v1 -> v2` 消融审计报告 | `ARCHIVED_V2_1` | `results/phase1_r2/figures/fig_p1_r2_01..04.{png,pdf}`, `qa_p1_r2_audit_report.md` | 四组 PNG+PDF 重新生成；8/8 硬门禁 PASS | `[x]` | WorkBuddy + Cursor `R2.1` |

---

## 3. Round 1 基线工单归档记录（`v1`，原样保留）

| 工单 ID | 任务模块 | 状态 | 实际采用数据源/API通道 | 首轮样本量 / 归档说明 | QA | 完成时间 |
| :--- | :--- | :--- | :--- :--- | :--- | :---: | :--- |
| **WB-T01** | 色彩物理转换底座与黄经/环状统计工具库 | `ARCHIVED_V1` | `colour-science 0.4.7` 对齐 + `ephem 4.2.1` | 色彩双通道自检 max err `5.17e-07`；15 个节气时刻与历书完全一致 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T02** | MODIS MCD43A4 四大研究区首轮采样 | `ARCHIVED_V1` | Planetary Computer STAC `modis-43A4-061` + `esa-worldcover` | 524/576 组有数据，13,630,320 像元；暴露秦岭跨分幅 8 节气缺失与子区轮换问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T03** | PhenoCam v3.0 地面平视色度序列校准 | `ARCHIVED_V1` | PhenoCam v3.0 API + 50 个 `*_1day.csv` | 72 行全填充，151,377 条日观测（北美同纬度落叶林 17 站质量极佳） | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T04** | 《全唐诗》《全宋诗》首轮耦合检索 | `ARCHIVED_V1` | `chinese-poetry` master tarball（唐 57,607 / 宋 254,248 首） | 仅检联内时间词得 1,788 联；200 行抽样暴露裸“金/粉/素”与漏诗题问题 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T05** | 日本《袭の色目》与中国传统色参考表清洗 | `ARCHIVED_V1` | LinkData `rdf1s7188i` (95 条) + `china-color` (384 色) | 95 行双层丝绸色表 0 未解析色名；首轮中点坍缩已在 R2 展开修复 | `[x]` | WorkBuddy (2026-12-02) |
| **WB-T06** | 首轮未中心化模型对决与诊断图 | `ARCHIVED_V1` | `results/phase1_mvp/` | 如实报告未中心化裸距离下 Go/No-Go 未达成，触发 Round 2 重构并大获成功 | `[x]` | WorkBuddy (2026-12-02) |
