# P01-SCA: Seasonal Chromatic Surprise & Cultural Aesthetics

> **Working Title**: *Cultural seasonal palettes encode chromatic surprise rather than environmental averages across civilizations*
>
> **中文工作副标题**：人类时令色彩美学编码自然物候的“色度惊奇”而非环境均值——基于卫星遥感、地面物候网与跨文明千年文献的定量检验

---

## 1. 核心科学问题（一句话命题）

人类文明（中国二十四节气与唐宋诗词、日本平安朝《袭の色目》、欧洲古典季节风景画）在编码四季与节候色彩时，**并不是对自然地表平均色彩的被动镜像（Mean Mirror），而是对年度自然色度流形的一阶时间突变与尾部极值（Bayesian Chromatic Surprise）的高通提取，并在冬季自然色度熵坍缩期切换为反相暖色心理补偿（Affective Compensation）；同时，唐→宋文化重心南迁的自然实验可定量分离“本地生态适应”与“黄河祖源物候印记（Ancestral Biome Imprint）”。**

---

## 2. 仓库导航（Cursor × WorkBuddy 协同入口）

如果你是接入本目录执行编程、数据采样与统计分析的自动化 Agent（**WorkBuddy**），请按以下顺序读取文件：

1. **目录与文件命名铁律**：[`FILE_CONVENTIONS.md`](./FILE_CONVENTIONS.md) —— 写任何脚本或导出任何 CSV/图片前必读。
2. **第一阶段可执行任务工单**：[`tasks/WORKBUDDY_PHASE1_TASKS.md`](./tasks/WORKBUDDY_PHASE1_TASKS.md) —— 按 `WB-T01` → `WB-T06` 顺序执行程序检索、数据采样、清洗与统计验证。
3. **机器可读标准配置**：
   - [`configs/study_regions_and_solar_terms.json`](./configs/study_regions_and_solar_terms.json)：核心研究区（黄河关中洛阳、长江太湖天目、日本京都关西、西欧温带对照区）自然植被采样范围与 24 节气太阳黄经精确定义。
   - [`configs/chinese_color_lexicon_seed.json`](./configs/chinese_color_lexicon_seed.json)：古汉语实景色彩词种子表、标准色度先验及**隐喻噪音强过滤黑名单**（如“红尘”“白发”“青史”“青云”）。
   - [`configs/chinese_historical_geo_anchors.json`](./configs/chinese_historical_geo_anchors.json)：唐宋诗词黄河核心区 vs 江南核心区古今历史地名锚点词典（带同诗跨区冲突剔除规则）。
   - [`configs/jp_traditional_dye_hex_map.json`](./configs/jp_traditional_dye_hex_map.json)：日本平安朝《袭の色目》传统染织色名标准 sRGB 色值表（含平安装束“青=麹塵叶绿 vs 縹=靛蓝”考据消歧）。
   - [`configs/data_schemas.json`](./configs/data_schemas.json)：`data/processed/` 与 `results/phase1_mvp/` 所有输出文件的字段名、数据类型与单位约束。
4. **任务进度与质检回填看板**：[`tasks/STATUS_BOARD.md`](./tasks/STATUS_BOARD.md) —— 每完成一个子任务，在此登记样本量、QA 校验结果与关键统计量。

### 科研设计文档（`docs/`）

- [`docs/01_novelty_and_literature_audit.md`](./docs/01_novelty_and_literature_audit.md)：中英文文献深度查重报告、邻近高影响论文矩阵与审稿人攻防预案。
- [`docs/02_theoretical_framework_and_models.md`](./docs/02_theoretical_framework_and_models.md)：色彩感知空间（OKLab/OKLCh & CIELAB）、四大竞争假说数学公式与唐宋南迁自然实验计量模型。
- [`docs/03_phase1_roadmap_and_milestones.md`](./docs/03_phase1_roadmap_and_milestones.md)：第一阶段路线图、里程碑节点（M1–M4）与决定课题走向的“四张生死验证图”判据。
