# WorkBuddy 第一阶段自动化程序检索、采样与统计任务拆解书

**适用执行体**：WorkBuddy（自动化检索、编程与统计智能体）  
**协同审查端**：Cursor 科研架构端  
**工作根目录**：`seasonal-chromatic-aesthetics/`  
**前置必读文件**：
1. `FILE_CONVENTIONS.md`（命名规范、色彩物理转换准则、随机种子 `20261202`）
2. `configs/study_regions_and_solar_terms.json`（研究区经纬度框、自然植被掩膜、24节气太阳黄经表）
3. `configs/chinese_color_lexicon_seed.json`（古诗词实景色词表、节气防泄露掩膜、隐喻词黑名单）
4. `configs/data_schemas.json`（所有输出 CSV 的严格列名与类型定义）

---

## 全局执行守则（WorkBuddy 必读）

1. **禁止硬编码猜测数据**：所有外部数据必须通过程序真实拉取并落盘校验；若某个主接口因无密钥受阻，立即自动切换本工单提供的**免登录开源备选接口（Zero-Auth Fallback）**，严禁伪造合成模拟数据充当真实采样！
2. **Git 体积安全**：原始大体积 JSON/影像一律放入 `data/raw/`（已被 `.gitignore` 忽略），但在 `data/raw/<source>_manifest.json` 中记录下载 URL、文件数、SHA256/行数与拉取时间；清洗聚合后的标准表放入 `data/processed/`（单表 $< 10\text{ MB}$）并纳入 Git 提交。
3. **每完成一个工单（Ticket）**：运行自检断言（Assertions），更新 `tasks/STATUS_BOARD.md` 对应行的状态、样本量与核心指标，以便审查端快速核验。

---

## 任务拆解清单（按顺序执行 `WB-T01` → `WB-T06`）

---

### 【工单 WB-T01】色彩物理转换底座与天文太阳黄经工具库

- **目标脚本**：
  - `scripts/00_utils/s01_color_space_transforms.py`
  - `scripts/00_utils/s02_solar_longitude_24st.py`
  - `scripts/00_utils/s03_circular_and_permutation_stats.py`
- **具体编程要求**：
  1. **色彩空间双通道转换（`s01_color_space_transforms.py`）**：
     - 实现两套明确区分的输入接口：
       - `linear_reflectance_to_oklab_cielab(r_lin, g_lin, b_lin, exposure_scale=1.0)`：输入为 `[0, 1]` 线性物理反射率（如 MODIS Band1/Band4/Band3），直接经线性 sRGB/Rec.709（D65）矩阵转 CIE XYZ，再转 **OKLab $(L, a, b)$ / OKLCh $(L, C, h^\circ)$** 及 **CIELAB $(L^*, a^*, b^*)$**（**注意：线性反射率严禁再做 $x^{2.4}$ 去 Gamma 运算！** 同时提供 `exposure_scale` 参数支持按白板或全年 P99 反射率做适应性白平衡灵敏度测试）。
       - `srgb_hex_to_oklab_cielab(hex_str)`：输入为标准 Gamma 编码 sRGB（如 `#C83C23`，用于传统色卡与绘画图像），先做标准 sRGB 逆电光转换（Inverse EOTF）转线性光，再走同一套 XYZ → OKLab / CIELAB 管线。
     - 编写自检断言：验证纯白 `#FFFFFF`、标准红 `#FF0000`、中性灰线性反射率 `(0.18, 0.18, 0.18)` 的 OKLab 与 `colour-science` 库官方值误差 $< 10^{-5}$。
  2. **太阳视黄经精确切分（`s02_solar_longitude_24st.py`）**：
     - 使用 `ephem`（或天文黄经精确公式）实现 `date_to_solar_longitude(utc_datetime) -> float`（返回 $[0^\circ, 360^\circ)$）及 `date_to_solar_term_index(date) -> int`（返回 `1..24`，严格对齐 `configs/study_regions_and_solar_terms.json`）。
     - 自检断言：检验 2024–2026 年春分（$\lambda_\odot = 0^\circ$）、夏至（$90^\circ$）、秋分（$180^\circ$）、冬至（$270^\circ$）、立春（$315^\circ$）日期与紫金山天文台历书完全一致。
  3. **环状统计与相位旋转置换检验（`s03_circular_and_permutation_stats.py`）**：
     - 实现环状均值角 `circular_mean_deg(angles_deg, weights)`、Jammalamadaka–Sarma 环状相关系数 `circular_corr(alpha, beta)`。
     - 实现消除季节自相关伪显著性的核心检验器 `circular_phase_shift_test(series_x, series_y, metric_fn)`：对长度为 24（节气）或 12（月份）的周期序列做全部循环移位 + 随机反射/块自举（`SEED = 20261202`），输出真实效应量与经验零分布 $p$ 值。

---

### 【工单 WB-T02】卫星遥感 MODIS MCD43A4 自然景观 24 节气色度流形采样

- **目标脚本**：`scripts/01_remote_sensing/s01_fetch_modis_mcd43a4_solar_terms.py`
- **标准输出表**：`data/processed/env_modis_mcd43a4_24st_by_region_v1.csv`（严格遵循 `configs/data_schemas.json`）
- **程序化数据检索三通道方案（按环境可用性自动优选）**：
  - **通道 A（首选，免密钥零门槛公开云端 STAC）**：**Microsoft Planetary Computer STAC API**
    - Endpoint: `https://planetarycomputer.microsoft.com/api/stac/v1`
    - 集合：`modis-43A4-061`（MODIS 500m NBAR 双向反射率校正产品：Band 1 Red, Band 4 Green, Band 3 Blue + Mandatory QA 波段）与 `modis-12Q1-061` / `esa-worldcover`（土地覆被掩膜）。无需注册账号，直接通过 `planetary_computer.sign_inplace` 读取各研究区 `natural_anchor_subzones` 的 COG 窗口切片！
  - **通道 B（免密钥高速轻量化备选）**：**ORNL DAAC MODIS Global Subsets REST API**
    - Endpoint: `https://modis.ornl.gov/rst/api/v1/MCD43A4/subset` 与 `MCD12Q1/subset`（纯 HTTP JSON 接口，无需任何 Token）。在 `configs/study_regions_and_solar_terms.json` 定义的 4 大研究区各 `natural_anchor_subzones` 内均匀布设自然林地采样样方（如每区 15–30 个 $3\text{ km} \times 3\text{ km}$ 纯自然森林样点，跨越 2001–2025 年），拉取全时间序列像元级反射率与 QA 标记。
  - **通道 C（若运行环境已配置 GEE 凭据）**：Google Earth Engine `ee.ImageCollection("MODIS/061/MCD43A4")`。
- **关键科学处理逻辑（防踩坑重点）**：
  1. **严苛掩膜**：利用 `MCD12Q1`（IGBP 类别 `1..11`）或 `ESA WorldCover`（类别 `10, 20, 30, 90`）剔除城市（13）、水体（17）和现代集约农田（12, 14）；同时输出一份 `all_non_urban`（保留传统农田）作为对比层（`mask_type` 字段区分）。
  2. **辐射与积雪分离**：剔除高云/劣质反演像元（BRDF Albedo Band Quality > 1）；利用 NDSI 或高反射率阈值统计每个节气的 `snow_fraction`，主色度分布统计无云像元，并记录积雪覆盖比例用于冬季分析。
  3. **核心指标计算（每研究区 × 每节气 $t=1..24$）**：
     - 空间平均色 `mean_oklab_L/a/b`（对应模型 $M_1$）；
     - 二维 $(a,b)$ 直方图分布 $P_{r,t}(a,b)$（建议固定网格 $a \in [-0.25, 0.25], b \in [-0.25, 0.25]$，平滑伪计数 Laplace $\alpha=10^{-6}$ 防零除）及其香农熵 `spatial_entropy_bits`；
     - **时序惊奇度指标（对应模型 $M_2$）**：计算 $D_{\text{KL}}(P_{r,t} \,\|\, P^{\text{prior}}_{r,t})$，以及逐像元惊奇值 $S_i = \log_2 \frac{P_{r,t}(a_i,b_i)}{P^{\text{prior}}_{r,t}(a_i,b_i)}$ 排名前 5% 正异常像元的质心 `surprise_centroid_oklab_L/a/b` 与极坐标 `surprise_centroid_oklch_C/h_deg`（其中 $P^{\text{prior}}_{r,t} = 0.85 P_{r,t-1} + 0.15 P_{r,\text{annual}}$）。

---

### 【工单 WB-T03】PhenoCam v3.0 地面平视物候相机星-地视角校准

- **目标脚本**：`scripts/02_phenocam/s01_extract_phenocam_chromatic_series.py`
- **标准输出表**：`data/processed/env_phenocam_24st_calibration_v1.csv`
- **程序化检索入口（公开免鉴权 HTTP）**：
  - 站点元数据列表：`https://phenocam.nau.edu/api/cameras/?format=json&limit=2000`（筛选温带/亚热带落叶林 `DB` 与混交林 `MF`/`EB` 站点，按东亚温带/日本韩国中国可用站、北美同纬度同气候带 `30°N–40°N` 高质量长序列站、西欧温带站三组汇总）。
  - 站点日尺度 ROI 统计 CSV：通过 API 获取各站 ROI 列表（`https://phenocam.nau.edu/api/roilists/?site=<sitename>&format=json`），直接下载官方预计算的 `*_1day.csv`（内含日均 `r_mean`, `g_mean`, `b_mean`, `gcc_mean`, `rcc_mean`, `gcc_90` 等字段，单文件仅数百年 KB，极快！）。
- **校准目标**：
  - 将地面平视相机日均 RGB 转入 OKLab，按太阳视黄经聚合至 24 节气，计算均值轨迹与 Top 5% 惊奇轨迹，验证其与 `WB-T02` 卫星俯视轨迹的季节色相角相关性（写入诊断报告，回应“俯视 vs 平视”质疑）。

---

### 【工单 WB-T04】《全唐诗》《全宋诗》大语料检索、去隐喻提纯与南北分层

- **目标脚本**：`scripts/03_cultural_corpora/s01_parse_tang_song_seasonal_colors.py`
- **标准输出表**：
  - `data/processed/cul_tang_song_poetry_seasonal_colors_v1.csv`
  - `data/interim/poetry_color_audit_sample_200.csv`（随机抽取 200 条命中诗句及提取标签，供审查端做精确率审计！）
- **程序化检索公开数据源**：
  1. 主语料库：`https://github.com/chinese-poetry/chinese-poetry`（拉取 `全唐诗` `poet.tang.*.json` 约 5.5 万首与 `全宋诗` `poet.song.*.json` 约 25+ 万首；使用 `git clone --depth 1 --filter=blob:none --sparse` 仅检出唐宋诗目录，节省磁盘与带宽！）。
  2. 作者朝代分期与地理元数据增强：`https://github.com/rbnyng/OpenQTS`（Release 中的 `authors.json` / `all_poems.json`）+ 诗题/正文地名词典匹配：
     - **黄河北方组（`yellow_river_north`）**：诗题或正文明确含长安、洛阳、秦中、关中、终南、渭水、黄河、嵩山、太行、汴京/开封（北宋北方）等地名锚点，或已知长期定居关洛之诗作；
     - **江南南方组（`jiangnan_south`）**：诗题或正文明确含临安/杭州、西湖、姑苏/苏州、吴中、金陵/建康、扬州、太湖、钱塘、越州/会稽、松江、浙东/浙西等地名锚点，或南宋核心江南诗人群体作品。
- **四步无泄露清洗管线（严格读取 `configs/chinese_color_lexicon_seed.json`）**：
  1. **时间锚定**：识别诗题/序/正文中的明确 24 节气词（入 `solar_term_24` 表）或明确 12 农历月份/孟仲季时令词（入 `lunar_month_12` 表；注意一首诗若跨多个季节对比，如“春风…秋月…”，按**单联局部就近时间锚定**，若同句含多季对比则标记排除，避免季节串味！）。
  2. **Step A 自泄露屏蔽**：先将命中的节气名与节日名本身（如 `白露`、`小雪`、`大雪`、`清明`）替换为占位符 `[TIME_MASK]`，**绝不允许把“白露”的“白”字当成色彩词统计进去**！
  3. **Step B 隐喻黑名单剔除**：将 `metaphor_blacklist` 中的所有社会/人体/官职固定搭配（如 `白发`、`红尘`、`青云`、`青史`、`黄泉`、`丹心`、`朱门`、`青衫`）替换为 `[META_MASK]`。
  4. **Step C 物候实景共现门控 & “青”字上下文消歧**：
     - `strict_phenological` 模式：仅保留同一联（上下两句）内同时出现至少 1 个 `natural_scene_anchors`（植物/山水/天象/动物）的色彩词。
     - 对单字 `青` 进行规则消歧：若同句共现 `草/柳/苔/林/叶/麦/秧/芜/桑`，映射至绿系先验；若同句共现 `天/霄/云/山/峰/峦/黛/烟/水`，映射至青蓝翠黛先验。

---

### 【工单 WB-T05】日本平安朝《袭の色目》与传统 24 节气参考色卡标准化

- **目标脚本**：
  - `scripts/03_cultural_corpora/s02_clean_kasane_irome_palette.py`
  - `scripts/03_cultural_corpora/s03_fetch_cn_traditional_24st_bench.py`
- **标准输出表**：
  - `data/processed/cul_kasane_irome_seasonal_palettes_v1.csv`
  - `data/processed/cul_cn_384_traditional_24st_bench_v1.csv`
- **程序化检索公开数据源**：
  1. **日本《袭の色目》（Kasane no Irome）**：
     - 结构化条目源：`http://linkdata.org/download/rdf1s7188i/link/kasaneirome.txt`（含名称、表色名、里色名、着用月份摘要、季节分类）。
     - 日本传统染织标准色值映射：检索开源日本传统色标准色值表（JIS Z 8102 惯用色名 / `nipponcolors` / 定本かさね色目公开 RGB 表，覆盖 `白`、`蘇芳`、`濃蘇芳`、`紅梅`、`萌黄`、`女郎花`、`淡青`、`二藍`、`朽葉`、`山吹`、`縹`、`檜皮色`、`香色` 等全部平安色名；将该色名映射字典保存至 `configs/jp_traditional_dye_hex_map.json` 备查）。
     - 计算每组袭色目的表色 OKLab、里色 OKLab、表里双色视觉对比度 `pair_contrast_oklab_de` 以及模拟丝绸半透明叠穿混合色（$0.65 \times \text{表} + 0.35 \times \text{里}$ 线性光混合后转 OKLab）。
  2. **中国传统 384 色（24 节气分组）参考基准**：
     - 从 GitHub 公开仓库（如检索 `china-color` / `chinese-colors` 含 24 节气 72 候 384 色 JSON）拉取色名、节气归属与 HEX 值，转入 OKLab 存为 `cul_cn_384_traditional_24st_bench_v1.csv`（注：仅作现代文献考据对照基准，主统计检验以唐宋一手古籍语料与平安朝一手古籍为准）。

---

### 【工单 WB-T06】四大竞争模型统计对决、敏感性检验与“四张生死图”绘制

- **目标脚本**：
  - `scripts/04_modeling_and_stats/s01_fit_competing_models_and_permtest.py`
  - `scripts/04_modeling_and_stats/s02_test_tang_song_biome_shift.py`
  - `scripts/04_modeling_and_stats/s03_generate_phase1_mvp_figures.py`
- **核心统计分析任务**：
  1. **均值 vs 惊奇对决（检验核心命题 1）**：
     - 在中国（黄河遥感 vs 唐诗；江南遥感 vs 宋诗）与日本（京都遥感 vs 袭色目）两套体系上，定量对比 $M_1$（环境均值）、$M_2$（贝叶斯色度惊奇 Top 5% / Boltzmann 重加权）、$M_3$（熵控冬季暖色补偿切换）、$M_4$（五行五色礼制先验）对文化色度轨迹的拟合优度（欧氏均方误差 RMSE、余弦/环状色相相关性 $r_{\text{circ}}$、分布 Jensen–Shannon 散度、AIC/BIC）。
     - 全部运行 `N_PERM = 10000` 环状相位旋转置换检验，输出真实 $p_{\text{perm}}$。
  2. **冬季反相补偿检验（检验核心命题 2）**：
     - 分段回归检验生长季（ST03–ST18）与休眠枯凋季（ST19–ST02）自然景观色度熵 / 暖色比例与文化暖色比例及双色对比度之间的斜率跳变（Chow test / 门控阈值估计）。
  3. **唐（黄河）→ 宋（江南）南迁自然实验（检验核心命题 3）**：
     - 计算 $2 \times 2$ 跨区域匹配矩阵：`Corr(唐诗北方, 黄河遥感)` vs `Corr(唐诗北方, 江南遥感)`，以及 `Corr(宋诗江南, 江南遥感)` vs `Corr(宋诗江南, 黄河遥感)`；
     - 拟合凸组合生态适应系数 $\hat{\alpha} \in [0, 1]$（并带 Bootstrap 95% 置信区间），对比“节气命题诗”与“一般时令写景诗”的 $\hat{\alpha}$ 差异。
  4. **输出全部图表与自检报告**：
     - 按 `docs/03_phase1_roadmap_and_milestones.md` 第二节规范输出 `fig_p1_01` 至 `fig_p1_04`（`.png` 300 DPI + `.pdf`）；
     - 输出 `results/phase1_mvp/tables/stat_p1_competing_models_aic_bic.csv` 与 `stat_p1_permutation_pvalues_summary.json`；
     - 自动汇总生成 `results/phase1_mvp/diagnostics/qa_p1_data_audit_report.md`（含样本总量、缺失率、PhenoCam-MODIS 一致性、古诗抽样复核示例、异常值警报）。
