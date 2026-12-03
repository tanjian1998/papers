# WorkBuddy Phase 2 执行任务书：欧洲风景画第三文明闭环、诗歌精确历法重提取与顶刊五主图统合

> **阶段代号**：`P01-SCA · Phase 2 (Global Three-Civilization Closure & Publication Synthesis)`
> **前置基线（已锁死，严禁覆盖）**：
> - `data/processed/env_modis_mcd43a4_24st_by_region_v2.csv`（384 行，四大自然区 24/24 节气全满，53.32M 有效像元）
> - `data/processed/env_phenocam_24st_calibration_v2.csv`（72 行，含地面平视一阶导数与返青/衰老速率）
> - `data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv`（已在提交 `a7b3a59` 完成旧历四季 `[1..3],[4..6],[7..9],[10..12]` 修正，108 行）
> - `data/processed/cul_cn_384_traditional_24st_bench_v1.csv`（中国传统色 24 节气现代设计色卡基准表）
> - `results/phase1_mvp/` 与 `results/phase1_r2/`（作为 Phase 1 & R2 历史证据原样保留；Phase 2 新结果统一输出至 **`results/phase2_global/`**）

---

## 0. 全局铁律（Anti-Hallucination & Scientific Rigor Rules）

1. **100% 真实开放数据，零合成/零插值/零硬编码曲线**：API 网络请求若遇单条超时或缩略图 404，如实记录跳过计数到 `data/raw/*_manifest.json`；任何博物馆 API 样本数若低于预期，宁可合并多馆真实开放样本，绝不伪造任何一幅画作记录。
2. **严格图像色彩物理管线**：所有博物馆画作缩略图（JPEG/PNG，sRGB 编码）必须通过 `scripts/01_utils/color_space_oklab.py` 先执行 **sRGB 逆伽马线性化（IEC 61966-2-1）**，在**线性 RGB 空间**求区域像素统计或像素级转 OKLab，严禁直接对 gamma 压缩的 `uint8 RGB` 求均值后转色彩空间。
3. **新输出隔离规范**：
   - 新增处理表命名：`cul_western_painting_seasonal_v1.csv`、`cul_tang_song_poetry_seasonal_colors_v3.csv`；
   - 新增统计表与图统一存入：`results/phase2_global/tables/`、`results/phase2_global/figures/`、`results/phase2_global/diagnostics/`。

---

## WB-P2-T01：西欧古典季节风景画（1550–1920）多馆开放 API 采集与 OKLab 色度提取

### 1.1 科学目标
在 Round 2 的跨区特异性矩阵中，东亚唐宋诗歌与西欧温带自然区（`eu_western_temperate`）的物候导数完全不相关（$R^2 = 0.002 \sim 0.003$）。本工单旨在引入**第三大独立文明与第三种视觉媒介——西欧温带古典与印象派季节风景画**，检验：
1. 西欧季节风景画的地表/植被色度轨迹是否同样偏离静态遥感低彩度均值（$M_1$），并对西欧本土物候变化或光热季节对比作出响应；
2. 在 **3 文明 × 4 自然区对角线特异性矩阵** 中，西欧风景画是否显著优于拟合东亚季风区或与其本土海洋性温带物候（温和漫长的秋黄退绿期 + 冬季阴冷高灰蓝低彩度/暖光补偿）相耦合。

### 1.2 免密钥开放数据源（任选 2–3 个组合，确保真实有效画作总数 $N \ge 180$ 幅，覆盖春夏秋冬及 12 月份）
全部无需 API Key，遵守礼貌速率限制（并发 $\le 4$，带 `User-Agent: P01-SCA-Academic-Research/1.0` 与本地磁盘缓存 `data/raw/western_paintings_cache/`）：
1. **Art Institute of Chicago (AIC) Open Access API（首选主力，自带稳定 IIIF 图像）**：
   - 检索端点：`https://api.artic.edu/api/v1/artworks/search`
   - 过滤条件：`is_public_domain=true`，`artwork_type_title="Painting"`，检索标题/主题含明确季节或月份词（如 `"Spring"`, `"Summer"`, `"Autumn"`, `"Harvest"`, `"October"`, `"November"`, `"Winter"`, `"Snow"`, `"Frost"`, `"April"`, `"May"`, `"June"`, `"July"`, `"August"`, `"September"`, `"December"`, `"January"`, `"February"`, `"March"`）且含风景类目（`"landscape"`, `"countryside"`, `"forest"`, `"trees"`, `"river"`, `"meadow"`, `"field"`, `"orchard"`, `"valley"`），限定欧洲流派/画家出生国（French, Dutch, British, Flemish, German, Belgian, Swiss；年代 `1500 <= date_end <= 1925`）。
   - IIIF 缩略图 URL：`{iiif_url}/{image_id}/full/400,/0/default.jpg`（400px 宽度足够精确统计色度且流量极小！）。
2. **The Metropolitan Museum of Art (Met) Open Access API（主力补充）**：
   - 搜索端点：`https://collectionapi.metmuseum.org/public/collection/v1/search?isPublicDomain=true&hasImages=true&departmentId=11&q={season_keyword}`（`departmentId=11` 为 **European Paintings** 欧洲油画部，天然排除亚洲与现代抽象画！也可加 `departmentId=9` Drawings and Prints 中的水彩风景）。
   - 详情端点：`https://collectionapi.metmuseum.org/public/collection/v1/objects/{objectID}`，读取 `primaryImageSmall`、画家国籍/生卒年、`title`、`tags`（需含 `Landscapes` / `Trees` / `Seasons` / `Rivers` / `Fields` / `Snow` 等自然景物标签，**严格剔除纯室内肖像 `Portraits`、圣经室内叙事、静物瓶花 `Still Life`**，以免室内衣袍或背景暗角伪装成风景）。
3. **Wikidata SPARQL + Wikimedia Commons 缩略图（可选高精度补充，尤其适合补齐显式月份画作如老勃鲁盖尔《月令图》、莫奈/毕沙罗/西斯莱带明确创作年月与季节题名的纪年风景）**：
   - 端点：`https://query.wikidata.org/sparql`（查询 `wdt:P31 wd:Q3305213` 绘画 + `wdt:P136 wd:Q191163` 风景画 landscape art + 标题/depicts 含四季或月份 + 创作者属西欧国家 + `wdt:P18` Commons 图像，通过 `Special:FilePath/{filename}?width=400` 拉取缩略图）。

### 1.3 严格的季节/月份锚定与非风景剔除规则
- **季节/月份解析（严禁把画家姓氏或无关习语当季节，如 `"May"` 仅匹配大写月份/标题独立词且排除情态动词，`"March"` 排除 `"March of..."` 行军，`"Spring"` 排除 `"Offspring"`）**：
  - 优先提取**显式月份锚点**（1–12 月，直接对应公历月 `month_1..12` 及最近 2 个太阳黄经节气桶）；
  - 其次提取**显式四季锚点**（西欧公历气象季：`Spring = Months [3, 4, 5]`, `Summer = [6, 7, 8]`, `Autumn/Fall = [9, 10, 11]`, `Winter = [12, 1, 2]`——注意：**西欧画作使用公历气象季 `[3,4,5]` 是完全正确的，与东亚旧历 `[1,2,3]` 严格区分！**）；
  - 记录字段 `anchor_precision`：`explicit_month` vs `season_level`。
- **画框裁剪与天地分层采样（极其关键的遥感物理对齐设计！）**：
  1. 先裁掉四周各 **5% 边缘**（`border_crop = 0.05`），消除博物馆缩略图可能残留的金色木质画框或白边；
  2. 将画心分为：
     - **全画心（`full_canvas`）**；
     - **地表与林冠区（`lower_two_thirds`，高度方向 `[0.33H : 0.95H]`）**——剥离上 1/3 蓝天/白云大面积主导像素，使油画地表植被层与 MODIS/PhenoCam 地表反射率处于同一物理比较基准！
  3. 对每个有效像素转线性 RGB $\to$ OKLab $(L, a, b)$ 与 OKLCh $(L, C, h^\circ)$，排除极暗阴影死黑像素（$L < 0.12$，油画清漆老化暗部），计算单幅画作并在月份/节气层聚合：
     - 连续色度指标：`mean_oklab_L`, `mean_oklab_a`, `mean_oklab_b`, `mean_chroma_C`, `q90_chroma_C`（高彩度笔触焦点！油画家往往在大片低彩度基调上点缀高彩度秋叶/春花焦点）, `greenness_index` ($-a$), `yellowness_index` ($+b$), `intra_painting_contrast_de`（画内像素两两或分位数色差）, `spatial_entropy_bits`；
     - 与东亚五维色系完全同构的像素色系占比（按像素 OKLCh 色相/明度/彩度阈值划分）：`share_green_foliage`, `share_yellow_autumn`, `share_red_warm`, `share_white_snow`, `share_dark_earth_ochre`。
- **落盘文件**：
  - 单幅画作明细审计表：`data/interim/western_painting_artwork_level_v1.csv`（含 `artwork_id, museum_source, title, artist, nationality, year, matched_season, matched_months, image_url, n_valid_pixels, lower_greenness, lower_yellowness, lower_q90_C, ...`，方便审稿人逐幅核验！）；
  - 季节/12 月/24 节气标准聚合表：`data/processed/cul_western_painting_seasonal_v1.csv`；
  - 采集清单：`data/raw/western_painting_manifest.json`。

---

## WB-P2-T02：唐宋诗 `v3` 精确旧历四季修复重提取与 `exact_bin_only` 锐化分层

### 2.1 为什么要重跑（耗时仅约 2–3 分钟，直接复用本地 tarball）
Cursor 审计已在 `scripts/03_cultural_corpora/s04_parse_tang_song_seasonal_colors_v2.py` 中修复了两处细节：
1. 第 83 行旧历四季映射已从误写的 `{spring:[2,3,4], summer:[5,6,7], autumn:[8,9,10], winter:[11,12,1]}` 修正为东亚传统旧历 **`{spring:[1,2,3], summer:[4,5,6], autumn:[7,8,9], winter:[10,11,12]}`**；
2. 增补了 200 条人工抽样中发现的零星文言非色词掩码（`殷勤`、`翰墨`）。

### 2.2 新增升级要求（输出 `s04_parse_tang_song_seasonal_colors_v3.py` $\to$ `cul_tang_song_poetry_seasonal_colors_v3.csv`）
在复用 `s04_parse_tang_song_seasonal_colors_v2.py` 基础上，新增一个维度列或 `anchor_mode` 子类 **`exact_time_observational`**（单月/单节气精锐实景层）：
- 原先《春日》《秋兴》《冬夜》等宽泛四季诗题会把同一首诗复制展开到 3 个月份或 6 个节气（相当于在时间轴上卷积了一个宽度为 3 个月的方波低通滤波器，抹平了二月返青尖峰与九月霜叶尖峰）；
- 在 `v3` 表中同时保留：
  1. `observational_scene`（含修正为 `[1..3]` 后的四季展开，保持大样本高覆盖）；
  2. **`exact_bin_observational`**（**仅保留诗题或诗联中明确锚定到具体单月——如正月/二月/三月/仲春/暮春/九月/十月，或具体单个节气/节令——如立春/清明/重阳/冬至的实景诗**，不做 3 个月均摊！）；
  3. `ritual_propositional`（节气/节令岁时命题诗）。
- 导出新的 200 条抽样核验表 `data/interim/poetry_color_audit_sample_200_v3.csv`，确保 `leaked_count == 0`。

---

## WB-P2-T03：三文明统一竞争模型、唐宋南迁物理生态 $\alpha$ 模型与现代 `384色` 节气色卡溯源

编写脚本 `scripts/05_phase2_global/s01_three_civilizations_and_modern_trace.py`，一次性完成三大高影响力实证模块，输出至 `results/phase2_global/tables/`：

### 模块 A：三大文明（中国唐宋诗 `v3` + 日本平安《袭の色目》`v2` + 西欧风景画 `v1`）统一模型对决与 3×4 对角线生物地理矩阵
1. 对三大文明分别在本土自然区（黄河/江南、京都、西欧）运行公平同自由度 `k=2` 竞争模型（$M_1$ 静态色度 vs $M_2$ 一阶导数/正增量惊奇）及冬季反相熵补偿检验（$M_3$），统一报告：$R^2$、`LOO-R²`、$\Delta\text{AIC}$、Akaike weight、10,000 次环状相位旋转 $p_{\text{perm}}$；
2. 特别对比**三大媒介的时间响应阶数（Temporal Order across Media）**：
   - **瞬时言语媒介（唐宋诗歌）**：一阶导数高通滤波（$M_2 \gg M_1$）+ 隆冬红白反相补偿；
   - **持续穿戴礼制媒介（平安《袭の色目》）**：生长季林冠绿度包络追踪 + 隆冬表里色差 $\Delta E$ 反相熵补偿（$r = -0.857$）；
   - **具象架上视觉媒介（西欧风景画）**：定量测定其地表层平均色度 vs 90% 高彩度笔触焦点（`q90_chroma_C`）分别多大程度服从静态环境色（$M_1$）与季节光色惊奇（$M_2$ / $M_3$）！无论西欧油画偏向写实环境追踪还是高彩度焦点放大，只要诚实测出**“言语诗歌 > 礼制染织 > 写实油画”的预测编码导数阶梯（Media Abstraction–Derivative Hierarchy）**，本身就是极其漂亮的 *Nature Human Behaviour* 级认知美学定律！
3. 构建完整的 **文化体系 × 四大自然区（黄河、江南、京都、西欧 + 北美 PhenoCam）生物地理特异性矩阵**，检验本土生境匹配优势。

### 模块 B：唐→宋南迁直接物理生态凸组合模型（消除语料自指，直接锚定卫星物候）
彻底升级 H3 检验，不再拿稀疏的唐代江南诗做分母，而是直接用客观遥感曲线建模：
- 设物理预测器在标准化的 12 月/24 节气轴上由**黄河核心区 MODIS 特征 $\mathbf{z}^{\text{YR}}_t$** 与**江南核心区 MODIS 特征 $\mathbf{z}^{\text{JN}}_t$** 构成凸组合：
  $$\hat{y}_t(\alpha) = \beta_0 + \beta_1 \left[(1 - \alpha)\, z^{\text{YR}}_t + \alpha\, z^{\text{JN}}_t\right], \quad \alpha \in [0, 1]$$
  同时联合检验**冬季常绿留存差**（江南亚热带常绿阔叶林冬季 MODIS 绿度显著高于黄河落叶阔叶林：宋代江南实景诗的冬季绿色占比 `winter_green_retention` 是否显著高于黄河唐诗，而宋代岁时节令命题诗 `ritual_propositional` 是否仍固守北方枯冬/晚春历法相位）。
- 通过网格剖分似然剖面（Profile Likelihood）+ 月内多项计数 Bootstrap（1,000 次）估计：
  - $\hat{\alpha}(\text{Tang Yellow River obs})$（预期接近 $0$）；
  - $\hat{\alpha}(\text{Song Jiangnan obs})$（预期显著向 $1$ 偏移，体现对江南早春/晚秋及常绿冬景的在地生态顺应）；
  - $\hat{\alpha}(\text{Song Ritual/Calendrical})$（预期显著低于实景诗、偏向 $0$，量化千年“黄河历法祖源印记”！）。

### 模块 C：现代二十四节气传统色卡（`384色` / `XDDC` 范式）的文化基因定量溯源
读取首轮已清洗归档的 `data/processed/cul_cn_384_traditional_24st_bench_v1.csv`（24 节气 × 16 色 = 384 色）：
1. 计算每个节气的彩度均值 `mean_chroma_C`、色相分布、五维色系占比与节气内色差对比度；
2. 用多元回归 / 偏相关分解检验：现代二十四节气传统色卡在 24 节气上的色度演化，究竟是由**静态卫星地表色 $M_1$** 解释，还是由**自然物候导数惊奇 $M_2$ + 千年唐宋诗词色彩先验 + 冬季暖白补偿 $M_3$** 共同决定？
3. 这组结果将直接回答本课题开篇的现实科学追问：**为什么当代设计师与艺术家归纳的“二十四节气色彩体系”在视觉上如此鲜活且深具文化共鸣？因为它编码的是被千年诗歌提纯过的“物候惊奇导数”，而非卫星镜头下的低彩度地表均值！**

---

## WB-P2-T04：顶刊正刊标准五张主图（`Fig. 1–5`）与全套审计闭环

编写 `scripts/05_phase2_global/s02_generate_publication_figures.py`，在 `results/phase2_global/figures/` 下生成 300 DPI PNG + 矢量 PDF（排版对标 *Nature Human Behaviour* / *PNAS* 双栏宽度 `180 mm`，面板字母统一用粗体 **`a, b, c, d`**，配色色盲友好 Okabe–Ito / 东方传统墨金朱青克制学术配色，零文字遮挡）：

1. **`fig_main_01_mean_mire_and_chromatic_surprise.{png,pdf}`（Fig. 1 | 自然“均值泥潭”与文化高彩度惊奇流形）**：
   - `a` 四大自然区（黄河、江南、京都、西欧）MODIS 5,332 万自然像元在 OKLab $(a,b)$ 平面的低彩度第二象限聚类 vs 三大文明（唐宋诗、平安袭色目、西欧风景画焦点色 + 现代 384 节气色）的高彩度扩张轨迹；
   - `b–c` 春绿（正增量惊奇 $+S_t$）与秋黄（衰老退绿速率 $-dG/dt$）相对于静态自然均值 $M_1$ 的显著相位超前/导数锁定（含 PhenoCam 地面平视物候曲线同轴叠印）。
2. **`fig_main_02_media_hierarchy_and_model_competition.{png,pdf}`（Fig. 2 | 三大文明竞争模型对决与跨媒介时间滤波阶梯）**：
   - `a` 同自由度 `k=2` 竞争模型对决森林图/条形图（$\Delta\text{AIC}$、`LOO-R²` 与 10,000 次相位旋转经验 $p$ 值：唐诗、宋诗、袭色目、西欧油画）；
   - `b` **跨媒介认知滤波定律示意图与实测指标**：言语诗歌（一阶时间微分器） vs 宫廷礼服袭色（生长季包络 + 冬季层间对比补偿） vs 西欧风景画（地表基调 vs 90% 高彩度笔触焦点）；
   - `c` **3 文明 × 5 物候基准（黄河、江南、京都、西欧 MODIS + 北美 PhenoCam）生物地理特异性热力图**。
3. **`fig_main_03_cross_civilization_winter_compensation.{png,pdf}`（Fig. 3 | 隆冬自然熵坍缩期的跨文明反相心理补偿）**：
   - `a` 日本京都 MODIS 绿度 $G_t$ / 空间色度熵 $H_t$ vs 《袭の色目》含绿层（`r = +0.782`）与表里色差对比度 $\Delta E_{\text{omote-ura}}$（**`r = -0.857`, $p = 0.0019$**）镜像反相曲线（附代表性冬季袭色色块示意，如「雪の下」「椿」「氷」）；
   - `b` 中国唐宋诗词生长季绿叶向隆冬「雪白 + 红梅/暖色」的相变跃升；
   - `c` 西欧冬季雪景/霜景油画中的低熵背景与暖光/赭红焦点色差补偿对比。
4. **`fig_main_04_tang_song_ecological_plasticity_vs_imprint.{png,pdf}`（Fig. 4 | 唐→宋文化重心南迁：在地生态顺应 vs 黄河历法祖源印记）**：
   - `a` 黄河 vs 江南 MODIS 物候与常绿冬景差异对比；
   - `b` 唐北实景、宋江南实景（`exact_bin_observational`）与宋代岁时节令命题诗（`ritual_propositional`）的物理生态凸组合似然剖面 $\hat{\alpha} \in [0,1]$ 及 95% CI。
5. **`fig_main_05_modern_solar_term_palette_genealogy.{png,pdf}`（Fig. 5 | 当代二十四节气传统色卡体系的千年物候惊奇溯源）**：
   - `a` 24 节气环状色轮对比（内环：MODIS 自然地表真实平均色；中环：唐宋诗词高频物候色；外环：中国传统色 384 色节气代表色）；
   - `b` 方差分解 / 路径系数图：证明现代节气色卡彩度与色相结构主要由**物候导数惊奇（$M_2$）与古典诗词文化先验**驱动，而非静态地表均值（$M_1$）。

---

## 5. 完成后的打包与交付要求

全部自检通过后，生成轻量审查包 `seasonal-chromatic-aesthetics_phase2_global_bundle_YYYYMMDD.zip`（**不含** `data/raw/` 下大体积影像/画作图片缓存与 tarball，仅包含代码、配置、`data/processed/`、`data/interim/` 审计表、`results/phase2_global/` 全套图表与更新后的 `tasks/STATUS_BOARD.md`）：
- 硬门禁核验清单写入 `results/phase2_global/diagnostics/qa_phase2_global_audit_report.md`：
  1. 西欧季节风景画真实开放馆藏有效画作数 $N \ge 180$，四季与 12 月份覆盖无断档，无室内肖像混入；
  2. 唐宋诗 `v3` `leaked_count == 0`，旧历四季严格为 `[1..3],[4..6],[7..9],[10..12]`；
  3. 全部五张正刊主图 PNG (300 DPI) + PDF 齐备，文字清晰无重叠；
  4. `v1`、`v2` 数据表与 `phase1_mvp/`、`phase1_r2/` 历史产物完好无损。
