# P01-SCA: Seasonal Chromatic Surprise & Cultural Aesthetics

> **Working Title**: *Cultural seasonal palettes encode chromatic surprise rather than environmental averages across civilizations*
>
> **中文工作副标题**：人类时令色彩美学编码自然物候的“色度惊奇”而非环境均值——基于卫星遥感、地面物候网与跨文明千年文献的定量检验

---

## 1. 核心科学问题与当前阶段战果

人类文明（中国二十四节气与唐宋诗词、日本平安朝《袭の色目》、欧洲古典季节风景画）在编码四季与节候色彩时，**并不是对自然地表平均色彩的被动镜像（Mean Mirror），而是对年度自然色度流形的一阶时间突变与正增量惊奇（Chromatic Surprise）的高通提取，并在冬季自然色度熵坍缩期切换为反相高对比/暖色心理补偿（Affective Compensation）；同时，唐→宋文化重心南迁的自然实验可定量分离“在地生态顺应”与“黄河历法祖源印记”。**

- **Phase 1 / Round 2 里程碑裁定：`GO`（全面通过！）**
  - **MODIS 四大自然区 24/24 节气全满**（`384/384` 行，`5,332` 万有效自然植被像元，固定空间支撑集 0 读取失败）+ PhenoCam 地面平视物候网交叉验证；
  - **唐宋实景物候诗 12 月轴 8/8 组同自由度（`k=2`）对决中，物候导数/惊奇模型 $M_2$ 100% 击败静态环境均值 $M_1$**，全部置换显著（$p_{\text{perm}} \in [0.0018, 0.0435]$）且留一交叉验证 `LOO-R² = +0.268 ~ +0.736`（如宋诗江南秋黄 $R^2$: `0.006` $\to$ **`0.801`**, $\Delta\text{AIC} = -19.29$, $p = 0.0024$；唐诗黄河秋黄 $R^2$: `0.012` $\to$ **`0.781`**, $\Delta\text{AIC} = -18.10$, $p = 0.0034$）；
  - **平安朝《袭の色目》双律齐现**：生长季含绿层追踪京都绿度（**`r = +0.782`**, $p = 0.0379$），隆冬表里层间色差 $\Delta E_{\text{omote-ura}}$ 与京都空间色度熵 $H_t$ 呈极强反相补偿（**`r = -0.857`**, $p = 0.0019$）。

---

## 2. 仓库导航（Cursor × WorkBuddy 协同入口）

如果你是接入本目录执行编程、数据采样与统计分析的自动化 Agent（**WorkBuddy**），请按以下顺序读取文件：

1. **目录与文件命名铁律**：[`FILE_CONVENTIONS.md`](./FILE_CONVENTIONS.md) —— 写任何脚本或导出任何 CSV/图片前必读。
2. **【当前活跃】Phase 2（三文明全球闭环与顶刊五张主图统合）执行任务书**：[`tasks/WORKBUDDY_PHASE2_TASKS.md`](./tasks/WORKBUDDY_PHASE2_TASKS.md) —— 按 `WB-P2-T01` → `WB-P2-T04` 采集西欧季节风景画、重跑 `v3` 精确旧历诗词层、完成唐宋南迁物理生态 $\alpha$ 及现代 `384色` 节气色卡溯源，并生成正刊五张主图（历史工单归档于 [`tasks/WORKBUDDY_PHASE1_TASKS.md`](./tasks/WORKBUDDY_PHASE1_TASKS.md) 与 [`tasks/WORKBUDDY_ROUND2_TASKS.md`](./tasks/WORKBUDDY_ROUND2_TASKS.md)）。
3. **Round 2 审计裁定与 Phase 2 蓝图**：[`docs/05_round2_audit_verdict_and_phase2_plan.md`](./docs/05_round2_audit_verdict_and_phase2_plan.md) —— 详列 Round 2 实证战果、`R2.1` 历法/Z-空间修正细节与 Phase 2 顶刊架构。
4. **机器可读标准配置（`v1.1.0`）**：
   - [`configs/study_regions_and_solar_terms.json`](./configs/study_regions_and_solar_terms.json)：四大核心自然区（黄河关中洛阳、江南太湖天目、日本京都关西、西欧温带对照区）与 24 节气太阳黄经精确定义。
   - [`configs/chinese_color_lexicon_seed.json`](./configs/chinese_color_lexicon_seed.json)：古汉语实景色彩词种子表、标准色度先验及 180+ 复合词防误击掩码。
   - [`configs/chinese_historical_geo_anchors.json`](./configs/chinese_historical_geo_anchors.json)：唐宋诗词黄河核心区 vs 江南核心区古今历史地名锚点词典。
   - [`configs/jp_traditional_dye_hex_map.json`](./configs/jp_traditional_dye_hex_map.json)：日本平安朝《袭の色目》传统染织色名标准 sRGB 色值表。
   - [`configs/data_schemas.json`](./configs/data_schemas.json)：标准数据字段与类型约束。
5. **任务进度与质检回填看板**：[`tasks/STATUS_BOARD.md`](./tasks/STATUS_BOARD.md) —— 追踪全部阶段工单、样本量与核心统计指标。

### 科研设计文档（`docs/`）

- [`docs/01_novelty_and_literature_audit.md`](./docs/01_novelty_and_literature_audit.md)：中英文文献深度查重报告、邻近高影响论文矩阵与审稿人攻防预案。
- [`docs/02_theoretical_framework_and_models.md`](./docs/02_theoretical_framework_and_models.md)：色彩感知空间（OKLab/OKLCh & CIELAB）、竞争假说数学公式与唐宋南迁自然实验计量模型。
- [`docs/03_phase1_roadmap_and_milestones.md`](./docs/03_phase1_roadmap_and_milestones.md)：第一阶段路线图、里程碑节点与生死验证判据。
- [`docs/04_round1_forensic_audit_and_round2_redesign.md`](./docs/04_round1_forensic_audit_and_round2_redesign.md)：首轮法医级审计与 Round 2 重构规范。
- [`docs/05_round2_audit_verdict_and_phase2_plan.md`](./docs/05_round2_audit_verdict_and_phase2_plan.md)：Round 2 正式通关裁定、`R2.1` 修正与 Phase 2 全球三文明闭环蓝图。
